import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN              = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
CHANNEL_ID             = os.getenv("CHANNEL_ID", "YOUR_CHANNEL_ID_HERE")
CHECK_INTERVAL_MINUTES = int(os.getenv("CHECK_INTERVAL", "30"))
CHECK_INTERVAL_CRISIS  = int(os.getenv("CHECK_INTERVAL_CRISIS", "5"))

# ─── کلیدواژه‌های خبر فوری ───────────────────────────────────────────────────
BREAKING_KEYWORDS = [
    "breaking", "urgent", "alert", "just in", "developing",
    "عاجل", "خبر عاجل", "فوری", "خبر فوری",
    "killed", "dead", "attack", "explosion", "war", "crisis",
    "earthquake", "tsunami", "crash", "strike",
]

# ─── کلیدواژه‌های جنگ ایران-آمریکا ──────────────────────────────────────────
WAR_KEYWORDS = [
    # انگلیسی
    "iran", "iranian", "tehran",
    "us strike", "us attack", "american strike", "pentagon",
    "missile", "airstrike", "air strike", "irgc", "nuclear",
    "strait of hormuz", "hormuz", "middle east war",
    "sanctions iran", "iran war", "iran us", "iran attack",
    "trump iran", "israel iran",
    "centrifuge", "uranium", "enrichment", "natanz", "fordow",
    "proxy", "hezbollah", "houthi", "houthis",
    "centcom", "fifth fleet", "carrier strike",
    # عربی
    "إيران", "طهران", "الحرس الثوري", "الاتفاق النووي",
    "ضربة", "صاروخ", "الخليج",
    # فارسی
    "ایران", "آمریکا", "جنگ", "حمله", "موشک", "هسته‌ای",
    "تهران", "سپاه", "پاسداران", "تحریم", "برجام",
    "نفت", "خلیج فارس", "تنگه هرمز",
]

# ─── RSS Feeds ────────────────────────────────────────────────────────────────
RSS_FEEDS = [
    # ── فارسی ──
    {"name": "IRNA",        "url": "https://www.irna.ir/rss",                                                                 "lang": "fa", "category": "بین‌الملل"},
    {"name": "ISNA",        "url": "https://www.isna.ir/rss",                                                                 "lang": "fa", "category": "عمومی"},
    {"name": "BBC Persian", "url": "https://feeds.bbci.co.uk/persian/rss.xml",                                                "lang": "fa", "category": "بین‌الملل"},

    # ── انگلیسی ──
    {"name": "Reuters",     "url": "https://feeds.reuters.com/reuters/topNews",                                               "lang": "en", "category": "بین‌الملل"},
    {"name": "CNN",         "url": "http://rss.cnn.com/rss/edition.rss",                                                      "lang": "en", "category": "بین‌الملل"},
    {"name": "Fox News",    "url": "https://moxie.foxnews.com/google-publisher/world.xml",                                    "lang": "en", "category": "سیاسی"},
    {"name": "Axios",       "url": "https://api.axios.com/feed/",                                                             "lang": "en", "category": "سیاسی"},
    {"name": "Euronews",    "url": "https://www.euronews.com/rss",                                                            "lang": "en", "category": "بین‌الملل"},

    # ── عربی ──
    {"name": "Al Jazeera",  "url": "https://www.aljazeera.net/xml/rss/all.xml",                                               "lang": "ar", "category": "بین‌الملل"},
    {"name": "Al Arabiya",  "url": "https://www.alarabiya.net/tools/rss",                                                     "lang": "ar", "category": "سیاسی"},

    # ── پنتاگون و نظامی ──
    {"name": "Pentagon",        "url": "https://www.defense.gov/DesktopModules/ArticleCS/RSS.ashx?ContentType=1&Site=945&max=10", "lang": "en", "category": "نظامی"},
    {"name": "Defense News",    "url": "https://www.defensenews.com/arc/outboundfeeds/rss/?outputType=xml",                       "lang": "en", "category": "نظامی"},
    {"name": "CENTCOM",         "url": "https://www.centcom.mil/RSS/",                                                            "lang": "en", "category": "نظامی"},
    {"name": "Breaking Defense","url": "https://breakingdefense.com/feed/",                                                       "lang": "en", "category": "نظامی"},
    {"name": "Military Times",  "url": "https://www.militarytimes.com/arc/outboundfeeds/rss/?outputType=xml",                     "lang": "en", "category": "نظامی"},
]
