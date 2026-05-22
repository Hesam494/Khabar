import os
from dotenv import load_dotenv

load_dotenv()

# ─── Telegram ────────────────────────────────────────────────────────────────
BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
CHANNEL_ID = os.getenv("CHANNEL_ID", "YOUR_CHANNEL_ID_HERE")

# ─── Settings ────────────────────────────────────────────────────────────────
CHECK_INTERVAL_MINUTES = int(os.getenv("CHECK_INTERVAL", "30"))

# ─── Breaking News Keywords ───────────────────────────────────────────────────
BREAKING_KEYWORDS = [
    "breaking", "urgent", "alert", "just in", "developing",
    "عاجل", "خبر عاجل", "عاجل جداً",  # Arabic
    "فوری", "خبر فوری",  # Persian
    "killed", "dead", "attack", "explosion", "war", "crisis",
    "earthquake", "tsunami", "crash",
]

# ─── RSS Feeds ────────────────────────────────────────────────────────────────
RSS_FEEDS = [
    # ── فارسی ──
    {
        "name": "IRNA",
        "url": "https://www.irna.ir/rss",
        "lang": "fa",
        "category": "بین‌الملل",
    },
    {
        "name": "ISNA",
        "url": "https://www.isna.ir/rss",
        "lang": "fa",
        "category": "عمومی",
    },
    {
        "name": "BBC Persian",
        "url": "https://feeds.bbci.co.uk/persian/rss.xml",
        "lang": "fa",
        "category": "بین‌الملل",
    },

    # ── انگلیسی ──
    {
        "name": "Reuters",
        "url": "https://feeds.reuters.com/reuters/topNews",
        "lang": "en",
        "category": "بین‌الملل",
    },
    {
        "name": "CNN",
        "url": "http://rss.cnn.com/rss/edition.rss",
        "lang": "en",
        "category": "بین‌الملل",
    },
    {
        "name": "Fox News",
        "url": "https://moxie.foxnews.com/google-publisher/world.xml",
        "lang": "en",
        "category": "سیاسی",
    },
    {
        "name": "Axios",
        "url": "https://api.axios.com/feed/",
        "lang": "en",
        "category": "سیاسی",
    },
    {
        "name": "Euronews",
        "url": "https://www.euronews.com/rss",
        "lang": "en",
        "category": "بین‌الملل",
    },

    # ── عربی ──
    {
        "name": "Al Jazeera",
        "url": "https://www.aljazeera.net/xml/rss/all.xml",
        "lang": "ar",
        "category": "بین‌الملل",
    },
    {
        "name": "Al Arabiya",
        "url": "https://www.alarabiya.net/tools/rss",
        "lang": "ar",
        "category": "سیاسی",
    },
]
