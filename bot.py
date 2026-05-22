import asyncio
import logging
import sqlite3
import hashlib
import re
from datetime import datetime, timedelta
from collections import defaultdict

import feedparser
from telegram import Bot, Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from telegram.constants import ParseMode
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from deep_translator import GoogleTranslator

from config import (
    BOT_TOKEN, CHANNEL_ID, CHECK_INTERVAL_MINUTES, CHECK_INTERVAL_CRISIS,
    RSS_FEEDS, BREAKING_KEYWORDS, WAR_KEYWORDS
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
            is_war INTEGER DEFAULT 0,
            is_breaking INTEGER DEFAULT 0,
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS daily_stats (
            date TEXT PRIMARY KEY,
            total INTEGER DEFAULT 0,
            war_news INTEGER DEFAULT 0,
            breaking_news INTEGER DEFAULT 0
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

def mark_sent(news_id: str, title: str, source: str, category: str, is_war: bool, is_breaking: bool):
    conn = sqlite3.connect("news.db")
    c = conn.cursor()
    c.execute(
        "INSERT OR IGNORE INTO sent_news (id, title, source, category, is_war, is_breaking) VALUES (?,?,?,?,?,?)",
        (news_id, title, source, category, int(is_war), int(is_breaking))
    )
    today = datetime.now().strftime("%Y-%m-%d")
    c.execute("INSERT OR IGNORE INTO daily_stats (date) VALUES (?)", (today,))
    c.execute("""
        UPDATE daily_stats SET
            total = total + 1,
            war_news = war_news + ?,
            breaking_news = breaking_news + ?
        WHERE date = ?
    """, (int(is_war), int(is_breaking), today))
    conn.commit()
    conn.close()

def get_daily_stats() -> dict:
    conn = sqlite3.connect("news.db")
    c = conn.cursor()
    today = datetime.now().strftime("%Y-%m-%d")
    c.execute("SELECT total, war_news, breaking_news FROM daily_stats WHERE date = ?", (today,))
    row = c.fetchone()
    conn.close()
    if row:
        return {"total": row[0], "war": row[1], "breaking": row[2]}
    return {"total": 0, "war": 0, "breaking": 0}

def get_weekly_stats() -> list:
    conn = sqlite3.connect("news.db")
    c = conn.cursor()
    c.execute("""
        SELECT date, total, war_news, breaking_news
        FROM daily_stats
        ORDER BY date DESC LIMIT 7
    """)
    rows = c.fetchall()
    conn.close()
    return rows

def get_source_stats() -> list:
    conn = sqlite3.connect("news.db")
    c = conn.cursor()
    c.execute("""
        SELECT source, COUNT(*) as cnt
        FROM sent_news
        WHERE sent_at >= datetime('now', '-7 days')
        GROUP BY source ORDER BY cnt DESC LIMIT 10
    """)
    rows = c.fetchall()
    conn.close()
    return rows

# ─── Translation ─────────────────────────────────────────────────────────────

def translate_to_persian(text: str, source_lang: str = "auto") -> str:
    if not text or not text.strip():
        return text
    try:
        translated = GoogleTranslator(source=source_lang, target='fa').translate(text)
        return translated or text
    except Exception as e:
        logger.warning(f"Translation failed: {e}")
        return text

# ─── War/Breaking Detection ───────────────────────────────────────────────────

def is_war_news(title: str, summary: str = "") -> bool:
    text = (title + " " + summary).lower()
    return any(kw.lower() in text for kw in WAR_KEYWORDS)

def is_breaking(title: str) -> bool:
    title_lower = title.lower()
    return any(kw.lower() in title_lower for kw in BREAKING_KEYWORDS)

def news_priority(news: dict) -> int:
    """Higher = more important. Used for sorting."""
    if news["is_war"] and news["breaking"]:
        return 100
    if news["is_war"]:
        return 80
    if news["breaking"]:
        return 60
    return 10

# ─── News Fetching ────────────────────────────────────────────────────────────

def fetch_news() -> list[dict]:
    all_news = []
    for feed_info in RSS_FEEDS:
        try:
            feed = feedparser.parse(feed_info["url"])
            for entry in feed.entries[:6]:
                title_orig = entry.get("title", "").strip()
                summary_orig = entry.get("summary", entry.get("description", "")).strip()
                summary_orig = re.sub(r'<[^>]+>', '', summary_orig)[:400]
                link = entry.get("link", "")

                news_id = hashlib.md5(link.encode()).hexdigest()
                if is_sent(news_id):
                    continue

                war = is_war_news(title_orig, summary_orig)
                breaking = is_breaking(title_orig)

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
                    "category": "⚔️ جنگ ایران-آمریکا" if war else feed_info["category"],
                    "breaking": breaking,
                    "is_war": war,
                    "lang": feed_info["lang"],
                })
        except Exception as e:
            logger.error(f"Error fetching {feed_info['name']}: {e}")

    # Sort by priority
    all_news.sort(key=news_priority, reverse=True)
    return all_news

# ─── AI Summary ──────────────────────────────────────────────────────────────

def ai_summarize(title: str, summary: str) -> str:
    """Simple extractive summary - returns condensed version."""
    if not summary:
        return ""
    sentences = re.split(r'[.!?]', summary)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
    return ". ".join(sentences[:2]) + "." if sentences else summary[:200]

# ─── Message Formatting ───────────────────────────────────────────────────────

CATEGORY_EMOJI = {
    "سیاسی": "🏛",
    "اقتصادی": "💰",
    "ورزشی": "⚽",
    "فناوری": "💻",
    "بین‌الملل": "🌍",
    "عمومی": "📰",
    "⚔️ جنگ ایران-آمریکا": "⚔️",
    "نظامی": "🪖",
}

SOURCE_FLAG = {
    "Fox News": "🇺🇸", "CNN": "🇺🇸", "Axios": "🇺🇸",
    "Reuters": "🌐", "Euronews": "🇪🇺",
    "Al Jazeera": "🇶🇦", "Al Arabiya": "🇸🇦",
    "IRNA": "🇮🇷", "ISNA": "🇮🇷", "BBC Persian": "🇬🇧",
    "Pentagon": "🏛🇺🇸", "Defense News": "⚔️🇺🇸", "CENTCOM": "🎖🇺🇸",
    "Breaking Defense": "💥🇺🇸", "Military Times": "🪖🇺🇸",
}

def format_message(news: dict) -> str:
    # Header
    if news["is_war"] and news["breaking"]:
        header = "🚨⚔️ <b>خبر فوری | جنگ ایران-آمریکا</b>"
    elif news["is_war"]:
        header = "⚔️ <b>جنگ ایران-آمریکا</b>"
    elif news["breaking"]:
        header = "🚨 <b>خبر فوری</b>"
    else:
        emoji = CATEGORY_EMOJI.get(news["category"], "📰")
        header = f"{emoji} <b>{news['category']}</b>"

    flag = SOURCE_FLAG.get(news["source"], "📡")
    summary = ai_summarize(news["title_orig"], news["summary_fa"])

    msg = f"{header}\n"
    msg += "━━━━━━━━━━━━━━━━\n"
    msg += f"<b>{news['title_fa']}</b>\n\n"
    if summary:
        msg += f"📝 {summary}\n\n"
    msg += f"{flag} <b>منبع:</b> {news['source']}  |  🕐 {datetime.now().strftime('%H:%M')}\n"
    msg += f"🔗 <a href='{news['link']}'>مطالعه کامل</a>"
    return msg

def format_war_alert(news: dict) -> str:
    """Special urgent format for war news."""
    flag = SOURCE_FLAG.get(news["source"], "📡")
    msg = "🔴🔴🔴 <b>هشدار فوری</b> 🔴🔴🔴\n"
    msg += "⚔️ <b>جنگ ایران - آمریکا</b>\n"
    msg += "━━━━━━━━━━━━━━━━\n"
    msg += f"<b>{news['title_fa']}</b>\n\n"
    if news["summary_fa"]:
        msg += f"{news['summary_fa'][:300]}\n\n"
    msg += f"{flag} {news['source']}  |  🕐 {datetime.now().strftime('%H:%M - %d/%m/%Y')}\n"
    msg += f"🔗 <a href='{news['link']}'>مطالعه کامل</a>"
    return msg

# ─── Send to Telegram ─────────────────────────────────────────────────────────

async def send_news(bot: Bot, news: dict):
    try:
        if news["is_war"] and news["breaking"]:
            text = format_war_alert(news)
        else:
            text = format_message(news)

        await bot.send_message(
            chat_id=CHANNEL_ID,
            text=text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=False,
        )
        mark_sent(news["id"], news["title_fa"], news["source"],
                  news["category"], news["is_war"], news["breaking"])
        logger.info(f"{'⚔️ WAR' if news['is_war'] else '📰'} Sent: {news['title_fa'][:50]}")
        await asyncio.sleep(2)
    except Exception as e:
        logger.error(f"Failed to send: {e}")

async def check_and_send_news(bot: Bot):
    logger.info("Checking news...")
    news_list = fetch_news()

    war_breaking = [n for n in news_list if n["is_war"] and n["breaking"]]
    war_regular  = [n for n in news_list if n["is_war"] and not n["breaking"]]
    breaking     = [n for n in news_list if not n["is_war"] and n["breaking"]]
    regular      = [n for n in news_list if not n["is_war"] and not n["breaking"]]

    for news in war_breaking + war_regular + breaking + regular:
        await send_news(bot, news)

    total = len(news_list)
    logger.info(f"Done. ⚔️{len(war_breaking)+len(war_regular)} war | 🚨{len(breaking)} breaking | 📰{len(regular)} regular")

# ─── Daily Summary ────────────────────────────────────────────────────────────

async def send_daily_summary(bot: Bot):
    stats = get_daily_stats()
    source_stats = get_source_stats()

    sources_text = "\n".join([f"  • {s[0]}: {s[1]} خبر" for s in source_stats[:5]])
    msg = "📊 <b>گزارش روزانه اخبار</b>\n"
    msg += f"📅 {datetime.now().strftime('%d/%m/%Y')}\n"
    msg += "━━━━━━━━━━━━━━━━\n"
    msg += f"📰 کل اخبار امروز: <b>{stats['total']}</b>\n"
    msg += f"⚔️ اخبار جنگ: <b>{stats['war']}</b>\n"
    msg += f"🚨 اخبار فوری: <b>{stats['breaking']}</b>\n\n"
    msg += f"🏆 <b>پرخبرترین منابع (۷ روز):</b>\n{sources_text}"

    try:
        await bot.send_message(chat_id=CHANNEL_ID, text=msg, parse_mode=ParseMode.HTML)
        logger.info("Daily summary sent.")
    except Exception as e:
        logger.error(f"Failed to send daily summary: {e}")

# ─── Bot Commands ─────────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("⚔️ اخبار جنگ ایران-آمریکا", callback_data="war")],
        [InlineKeyboardButton("🚨 اخبار فوری", callback_data="breaking"),
         InlineKeyboardButton("📰 آخرین اخبار", callback_data="latest")],
        [InlineKeyboardButton("🏛 سیاسی", callback_data="cat_سیاسی"),
         InlineKeyboardButton("💰 اقتصادی", callback_data="cat_اقتصادی")],
        [InlineKeyboardButton("🌍 بین‌الملل", callback_data="cat_بین‌الملل"),
         InlineKeyboardButton("💻 فناوری", callback_data="cat_فناوری")],
        [InlineKeyboardButton("📊 آمار امروز", callback_data="stats")],
    ]
    await update.message.reply_text(
        "👋 سلام! به ربات خبری خوش اومدی.\n\n"
        "⚔️ اخبار جنگ ایران-آمریکا با بالاترین اولویت پوشش داده می‌شه.\n\n"
        "از منوی زیر استفاده کن:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    bot = context.bot

    if query.data == "war":
        await query.edit_message_text("⏳ در حال دریافت اخبار جنگ ایران-آمریکا...")
        all_news = fetch_news()
        war_news = [n for n in all_news if n["is_war"]][:8]
        if not war_news:
            await query.edit_message_text("❌ خبر جدیدی در مورد جنگ ایران-آمریکا یافت نشد.")
            return
        await query.edit_message_text(f"⚔️ {len(war_news)} خبر جنگ پیدا شد. در حال ارسال...")
        for news in war_news:
            await send_news(bot, news)

    elif query.data == "breaking":
        await query.edit_message_text("⏳ در حال دریافت اخبار فوری...")
        all_news = fetch_news()
        breaking = [n for n in all_news if n["breaking"]][:5]
        if not breaking:
            await query.edit_message_text("❌ خبر فوری جدیدی یافت نشد.")
            return
        await query.edit_message_text(f"🚨 {len(breaking)} خبر فوری پیدا شد.")
        for news in breaking:
            await send_news(bot, news)

    elif query.data == "latest":
        await query.edit_message_text("⏳ در حال دریافت آخرین اخبار...")
        news_list = fetch_news()[:6]
        if not news_list:
            await query.edit_message_text("❌ خبر جدیدی یافت نشد.")
            return
        await query.edit_message_text(f"✅ {len(news_list)} خبر پیدا شد. در حال ارسال...")
        for news in news_list:
            await send_news(bot, news)

    elif query.data == "stats":
        stats = get_daily_stats()
        weekly = get_weekly_stats()
        sources = get_source_stats()

        weekly_text = "\n".join([
            f"  📅 {r[0]}: {r[1]} خبر (⚔️{r[2]} جنگ | 🚨{r[3]} فوری)"
            for r in weekly
        ])
        sources_text = "\n".join([f"  • {s[0]}: {s[1]}" for s in sources[:5]])

        msg = f"📊 <b>آمار امروز:</b>\n"
        msg += f"📰 کل: {stats['total']} | ⚔️ جنگ: {stats['war']} | 🚨 فوری: {stats['breaking']}\n\n"
        msg += f"📆 <b>آمار ۷ روز گذشته:</b>\n{weekly_text}\n\n"
        msg += f"🏆 <b>منابع برتر هفته:</b>\n{sources_text}"
        await query.edit_message_text(msg, parse_mode=ParseMode.HTML)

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

async def war_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⚔️ در حال دریافت آخرین اخبار جنگ ایران-آمریکا...")
    all_news = fetch_news()
    war_news = [n for n in all_news if n["is_war"]][:8]
    if not war_news:
        await update.message.reply_text("❌ خبر جنگ جدیدی یافت نشد.")
        return
    for news in war_news:
        await send_news(context.bot, news)

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    stats = get_daily_stats()
    weekly = get_weekly_stats()
    sources = get_source_stats()

    weekly_text = "\n".join([
        f"  📅 {r[0]}: {r[1]} خبر (⚔️{r[2]} | 🚨{r[3]})"
        for r in weekly
    ])
    sources_text = "\n".join([f"  • {s[0]}: {s[1]}" for s in sources])

    msg = f"📊 <b>آمار امروز:</b>\n"
    msg += f"📰 کل: {stats['total']} | ⚔️ جنگ: {stats['war']} | 🚨 فوری: {stats['breaking']}\n\n"
    msg += f"📆 <b>هفت روز اخیر:</b>\n{weekly_text}\n\n"
    msg += f"🏆 <b>منابع برتر:</b>\n{sources_text}"
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)

# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    init_db()

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("news", news_command))
    app.add_handler(CommandHandler("war", war_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CallbackQueryHandler(button_handler))

    async def post_init(application):
        scheduler = AsyncIOScheduler()
        # Check news every X minutes
        scheduler.add_job(
            check_and_send_news, "interval",
            minutes=CHECK_INTERVAL_MINUTES,
            args=[application.bot],
            next_run_time=datetime.now()
        )
        # Daily summary at 22:00
        scheduler.add_job(
            send_daily_summary, "cron",
            hour=22, minute=0,
            args=[application.bot]
        )
        scheduler.start()
        logger.info("✅ Scheduler started!")

    app.post_init = post_init
    logger.info("🤖 Bot started!")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
