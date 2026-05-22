import asyncio
import logging
import sqlite3
import hashlib
from datetime import datetime
from typing import Optional

import feedparser
from telegram import Bot, Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from telegram.constants import ParseMode
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from deep_translator import GoogleTranslator
import requests
from config import (
    BOT_TOKEN, CHANNEL_ID, CHECK_INTERVAL_MINUTES,
    RSS_FEEDS, BREAKING_KEYWORDS
)

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ─── Database ────────────────────────────────────────────────────────────────

def init_db():
    conn = sqlite3.connect("news.db")
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS sent_news (
            id TEXT PRIMARY KEY,
            title TEXT,
            source TEXT,
            category TEXT,
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def is_sent(news_id: str) -> bool:
    conn = sqlite3.connect("news.db")
    c = conn.cursor()
    c.execute("SELECT 1 FROM sent_news WHERE id = ?", (news_id,))
    result = c.fetchone()
    conn.close()
    return result is not None

def mark_sent(news_id: str, title: str, source: str, category: str):
    conn = sqlite3.connect("news.db")
    c = conn.cursor()
    c.execute(
        "INSERT OR IGNORE INTO sent_news (id, title, source, category) VALUES (?, ?, ?, ?)",
        (news_id, title, source, category)
    )
    conn.commit()
    conn.close()

# ─── Translation ─────────────────────────────────────────────────────────────

def translate_to_persian(text: str, source_lang: str = "auto") -> str:
    """Translate text to Persian using Google Translate (free)."""
    if not text or not text.strip():
        return text
    try:
        translated = GoogleTranslator(source=source_lang, target='fa').translate(text)
        return translated or text
    except Exception as e:
        logger.warning(f"Translation failed: {e}")
        return text

# ─── News Fetching ────────────────────────────────────────────────────────────

def is_breaking(title: str) -> bool:
    title_lower = title.lower()
    return any(kw.lower() in title_lower for kw in BREAKING_KEYWORDS)

def fetch_news() -> list[dict]:
    all_news = []
    for feed_info in RSS_FEEDS:
        try:
            feed = feedparser.parse(feed_info["url"])
            for entry in feed.entries[:5]:  # Latest 5 from each source
                title_orig = entry.get("title", "").strip()
                summary_orig = entry.get("summary", entry.get("description", "")).strip()
                link = entry.get("link", "")

                # Remove HTML tags from summary
                import re
                summary_orig = re.sub(r'<[^>]+>', '', summary_orig)[:300]

                news_id = hashlib.md5(link.encode()).hexdigest()

                if is_sent(news_id):
                    continue

                # Translate if not Persian
                if feed_info["lang"] != "fa":
                    title_fa = translate_to_persian(title_orig, feed_info["lang"])
                    summary_fa = translate_to_persian(summary_orig, feed_info["lang"]) if summary_orig else ""
                else:
                    title_fa = title_orig
                    summary_fa = summary_orig

                all_news.append({
                    "id": news_id,
                    "title_fa": title_fa,
                    "title_orig": title_orig,
                    "summary_fa": summary_fa,
                    "link": link,
                    "source": feed_info["name"],
                    "category": feed_info["category"],
                    "breaking": is_breaking(title_orig),
                    "lang": feed_info["lang"],
                })
        except Exception as e:
            logger.error(f"Error fetching {feed_info['name']}: {e}")

    return all_news

# ─── Message Formatting ───────────────────────────────────────────────────────

CATEGORY_EMOJI = {
    "سیاسی": "🏛",
    "اقتصادی": "💰",
    "ورزشی": "⚽",
    "فناوری": "💻",
    "بین‌الملل": "🌍",
    "فوری": "🚨",
    "عمومی": "📰",
}

def format_message(news: dict) -> str:
    emoji = "🚨 خبر فوری" if news["breaking"] else CATEGORY_EMOJI.get(news["category"], "📰") + f" {news['category']}"
    source_flag = {
        "Fox News": "🇺🇸",
        "CNN": "🇺🇸",
        "Axios": "🇺🇸",
        "Reuters": "🌐",
        "Euronews": "🇪🇺",
        "Al Jazeera": "🇶🇦",
        "Al Arabiya": "🇸🇦",
        "IRNA": "🇮🇷",
        "ISNA": "🇮🇷",
        "BBC Persian": "🇬🇧",
    }.get(news["source"], "📡")

    msg = f"{emoji}\n\n"
    msg += f"<b>{news['title_fa']}</b>\n\n"
    if news["summary_fa"]:
        msg += f"{news['summary_fa']}\n\n"
    msg += f"{source_flag} <b>منبع:</b> {news['source']}\n"
    msg += f"🕐 {datetime.now().strftime('%H:%M')} | "
    msg += f"<a href='{news['link']}'>مطالعه کامل خبر</a>"
    return msg

# ─── Send to Telegram ─────────────────────────────────────────────────────────

async def send_news(bot: Bot, news: dict):
    try:
        text = format_message(news)
        await bot.send_message(
            chat_id=CHANNEL_ID,
            text=text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=False,
        )
        mark_sent(news["id"], news["title_fa"], news["source"], news["category"])
        logger.info(f"Sent: {news['title_fa'][:50]}")
        await asyncio.sleep(2)  # Avoid flood limits
    except Exception as e:
        logger.error(f"Failed to send news: {e}")

async def check_and_send_news(bot: Bot):
    logger.info("Checking for new news...")
    news_list = fetch_news()

    # Breaking news first
    breaking = [n for n in news_list if n["breaking"]]
    regular = [n for n in news_list if not n["breaking"]]

    for news in breaking:
        await send_news(bot, news)

    for news in regular:
        await send_news(bot, news)

    logger.info(f"Done. Sent {len(breaking)} breaking + {len(regular)} regular news.")

# ─── Bot Commands ─────────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("📰 آخرین اخبار", callback_data="latest")],
        [
            InlineKeyboardButton("🏛 سیاسی", callback_data="cat_سیاسی"),
            InlineKeyboardButton("💰 اقتصادی", callback_data="cat_اقتصادی"),
        ],
        [
            InlineKeyboardButton("🌍 بین‌الملل", callback_data="cat_بین‌الملل"),
            InlineKeyboardButton("💻 فناوری", callback_data="cat_فناوری"),
        ],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "👋 سلام! به ربات خبری خوش اومدی.\n\nاز منوی زیر استفاده کن:",
        reply_markup=reply_markup
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    bot = context.bot

    if query.data == "latest":
        await query.edit_message_text("⏳ در حال دریافت آخرین اخبار...")
        news_list = fetch_news()[:5]
        if not news_list:
            await query.edit_message_text("❌ خبر جدیدی یافت نشد.")
            return
        await query.edit_message_text(f"✅ {len(news_list)} خبر پیدا شد. در حال ارسال...")
        for news in news_list:
            await send_news(bot, news)

    elif query.data.startswith("cat_"):
        category = query.data.replace("cat_", "")
        await query.edit_message_text(f"⏳ در حال دریافت اخبار {category}...")
        all_news = fetch_news()
        cat_news = [n for n in all_news if n["category"] == category][:5]
        if not cat_news:
            await query.edit_message_text(f"❌ خبر جدیدی در دسته {category} یافت نشد.")
            return
        await query.edit_message_text(f"✅ {len(cat_news)} خبر {category} پیدا شد.")
        for news in cat_news:
            await send_news(bot, news)

async def news_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⏳ در حال بررسی اخبار جدید...")
    await check_and_send_news(context.bot)
    await update.message.reply_text("✅ بررسی اخبار انجام شد.")

# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    init_db()

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("news", news_command))
    app.add_handler(CallbackQueryHandler(button_handler))

    async def post_init(application):
        scheduler = AsyncIOScheduler()
        scheduler.add_job(
            check_and_send_news,
            "interval",
            minutes=CHECK_INTERVAL_MINUTES,
            args=[application.bot],
            next_run_time=datetime.now()
        )
        scheduler.start()
        logger.info("Scheduler started!")

    app.post_init = post_init

    logger.info("Bot started!")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
