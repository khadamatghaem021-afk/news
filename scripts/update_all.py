from concurrent.futures import ThreadPoolExecutor, as_completed
import calendar
import hashlib
import html as html_lib
import json
import math
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse
import urllib.request
import feedparser

IRAN_TZ = timezone(timedelta(hours=3, minutes=30))

DATA_DIR = Path("data")
PAGE_SIZE = 5
MAX_PAGES = 8
MAX_ITEMS_PER_SECTION = PAGE_SIZE * MAX_PAGES  # ۴۰ خبر در ۸ صفحه ۵تایی
DEFAULT_SUMMARY_LEN = 750
DEFAULT_FULL_LEN = 1200

CAFENET_CORE_KEYWORDS = [
    "کافی نت", "کافی‌نت", "نرخ خدمات", "تعرفه", "ثبت نام", "ثبتنام",
    "نام نویسی", "پیش ثبت نام", "فراخوان", "تمدید مهلت", "مهلت ثبت",
    "وام", "یارانه", "کالابرگ", "کارت سوخت", "سجام", "سهام عدالت",
    "اظهارنامه", "مالیات", "نوبت دهی", "تعویض پلاک", "گذرنامه",
    "نظام وظیفه", "ابلاغیه", "ثنا", "بیمه", "تامین اجتماعی", "مسکن",
    "نهضت ملی", "سیم کارت", "اینترنت", "پاسپورت", "گواهینامه", "خسارت",
    "اطلاعیه", "سامانه", "درگاه", "حساب", "بانک", "پرداخت", "مهلت",
    "آغاز", "شروع", "اعلام", "تمدید", "فیش حقوقی", "بازنشسته", "مستمری",
]

CARS_CORE_KEYWORDS = [
    "خودرو", "ایران خودرو", "ایران‌خودرو", "سایپا", "پارس خودرو",
    "بهمن موتور", "مدیران خودرو", "کرمان موتور", "فروش فوری", "پیش فروش",
    "فروش فوق العاده", "فروش فوق‌العاده", "یکپارچه", "قرعه کشی", "قرعه‌کشی",
    "ثبت نام خودرو", "بخشنامه فروش", "مادران", "جوانی جمعیت", "فرسوده",
    "اسقاط", "وارداتی", "ثبت نام", "ثبتنام", "تحویل خودرو", "تکمیل وجه",
    "وکالتی", "حساب وکالتی", "قیمت کارخانه", "ایرانخودرو", "ساینا", "کوییک",
    "تارا", "دنا", "پژو", "رانا", "سورن", "شاهین", "اطلس", "سهند",
]

EXAMS_ACTION_OR_EXAM_KEYWORDS = [
    "ثبت نام", "ثبتنام", "نام نویسی", "پیش ثبت نام", "تمدید مهلت", "مهلت ثبت",
    "آغاز ثبت", "شروع ثبت", "فراخوان", "کنکور", "سنجش", "آزمون", "استخدام",
    "استخدامی", "کارت ورود به جلسه", "اعلام نتایج", "نتایج اولیه", "نتایج نهایی",
    "تراز", "انتخاب رشته", "ظرفیت", "دفترچه", "کارنامه", "مهمانی", "انتقال",
    "اطلاعیه", "پذیرش", "مصاحبه", "امتیاز", "دعوت به همکاری", "آگهی",
    "امتحانات", "امتحان", "نهایی", "مدارس", "مدرسه", "معلم", "فرهنگیان",
    "مای مدیو", "سیدا", "شاد", "هدایت تحصیلی", "سمپاد", "تیزهوشان", "نمونه دولتی",
]

EXAMS_SUBJECT_KEYWORDS = [
    "کنکور", "سنجش", "آزمون", "استخدام", "استخدامی", "دانشگاه", "دانشجو",
    "فرهنگیان", "آموزش و پرورش", "کارشناسی", "ارشد", "دکتری", "ثبت نام",
    "وزارت علوم", "وزارت بهداشت", "فنی و حرفه ای", "فنی و حرفه‌ای", "علمی کاربردی",
    "آزاد اسلامی", "پیام نور", "داوطلب", "تحصیلی", "مدرسه", "مدارس", "دانش آموز",
    "دانش‌آموز", "معلم", "فرهنگیان", "تربیت معلم", "مای مدیو", "سیدا",
]

EXAMS_EXCLUDE_KEYWORDS = [
    "استقبال از نودانشجویان", "نودانشجویان", "روز دانشجو",
    "پست الکترونیکی من", "مدال های", "مدال‌های", "المپیاد",
    "شورای صنفی", "بسیج دانشجویی", "تغذیه دانشجویی",
]

NOTICES_CORE_KEYWORDS = [
    "اطلاعیه", "فراخوان", "ثبت نام", "ثبتنام", "نام نویسی", "تمدید مهلت",
    "مهلت ثبت", "آغاز ثبت", "شروع ثبت", "اعلام نتایج", "وام", "یارانه",
    "کالابرگ", "مالیات", "اظهارنامه", "بیمه", "مسکن", "خودرو", "سجام",
    "سهام عدالت", "نوبت دهی", "ابلاغیه", "ثنا", "کارت سوخت", "سامانه",
    "بخشنامه", "دستورالعمل", "پرداخت", "حمایتی", "بازنشسته",
]

IMPORTANT_KEYWORDS = [
    "فوری", "مهم", "تمدید مهلت", "آخرین مهلت", "پایان مهلت", "لغو",
    "آغاز ثبت نام", "شروع ثبت نام", "اعلام نتایج", "کارت ورود به جلسه",
    "حساب وکالتی", "فروش فوری", "فروش فوق العاده", "پیش فروش", "یکپارچه خودرو",
    "کالابرگ", "یارانه", "سهام عدالت", "ابلاغیه", "مالیات", "اظهارنامه",
    "نرخ خدمات", "تعرفه", "امتحان نهایی", "مای مدیو", "کنکور", "استخدامی",
    "هشدار", "اطلاعیه مهم", "تغییر زمان", "اصلاحیه",
]

STRICT_EXCLUDE_KEYWORDS = [
    "قابل توجه همکاران محترم", "ربات های ویژه ثبت نام", "ربات‌های ویژه ثبت نام",
    "مدیریت مغازه یا دفترکار",
    "تبلیغ", "تبلیغات", "رپورتاژ", "آگهی ویژه", "کد تخفیف",
    "فال", "طالع", "قرعه کشی تلگرام", "قرعه‌کشی تلگرام", "پروکسی", "فیلترشکن",
    "کسب درآمد", "بازاریابی", "پورسانت", "گروه تلگرامی",
    "کانال تلگرامی", "لینک گروه", "لینک کانال", "عضویت در گروه",
    "هشدار هواشناسی", "هواشناسی", "آلودگی هوا", "افزایش مصاعد", "مصاعد",
    "وزش باد", "پایداری جو",
    "آرای ارود سورن", "ارود سورن", "دستگاه کارآمد", "پیشنهاد عالی برای همکاران",
    "درآمد آسان", "معرفی امکان دریافت", "امکان دریافت پاداش",
    "بلوار وکیل",
]

BLOCKED_LINK_DOMAINS = (
    "isna.ir", "mehrnews.com", "tasnimnews.ir", "khabaronline.ir",
    "onlinecofe.ir", "cafeneti.com", "cofeeenet.ir", "farsnews.ir",
    "irna.ir", "yjc.ir", "tabnak.ir", "entekhab.ir", "asriran.com",
    "t.me", "telegram.me", "telegram.org", "eitaa.com", "rubika.ir",
    "ble.ir", "instagram.com", "eestekhdam.com", "e-estekhdam.com",
    "divar.ir", "sheypoor.com", "digikala.com", "torob.com", "emalls.ir",
)

CAR_PORTAL_RULES = [
    (["ایران خودرو", "ایران‌خودرو", "ایرانخودرو", "ikco", "تارا", "دنا", "پژو", "رانا", "سورن", "هایما"], "https://esale.ikco.ir"),
    (["سایپا", "پارس خودرو", "پارس‌خودرو", "saipa", "شاهین", "کوییک", "ساینا", "اطلس", "سهند", "آریا"], "https://saipa.iranecar.com"),
    (["بهمن موتور", "بهمن‌موتور", "bahman", "فیدلیتی", "دیگنیتی", "رسپکت", "کاپرا"], "https://bahman.iranecar.com"),
    (["کرمان موتور", "کرمان‌موتور", "kermanmotor", "جک", "کی ام سی", "kma", "x55", "j7"], "https://customer.kermanmotor.com"),
    (["مدیران خودرو", "mvm", "فونیکس", "fownix", "تیگو", "آریزو", "ایکس"], "https://mvm.iranecar.com"),
    (["وارداتی", "جانبازان", "خودرو وارداتی"], "https://salecars.ir"),
    (["فرسوده", "اسقاط", "نوسازی خودرو"], "https://nnhk.ir"),
    (["تعویض پلاک"], "https://nobatdehi.epolice.ir"),
]

PORTAL_RULES = [
    (["پیام نور", "گلستان پیام نور"], "https://reg.pnu.ac.ir"),
    (["منادا", "نقل و انتقال", "نقل‌وانتقال"], "https://monada.iau.ir"),
    (["دانشگاه آزاد", "آزاد اسلامی"], "https://azmoon.org"),
    (["کنکور", "سنجش", "پزشکی", "آزمون استخدامی", "تخصصی", "دکتری", "کارشناسی ارشد", "کارت ورود به جلسه", "اعلام نتایج"], "https://my.sanjesh.org"),
    (["آموزش و پرورش", "مدارس", "مای مدیو", "my.medu", "سیدا", "هدایت تحصیلی"], "https://my.medu.ir"),
    (["یارانه", "کالابرگ", "حمایتی"], "https://hemayat.mcls.gov.ir"),
    (["سجام"], "https://www.sejam.ir"),
    (["سهام عدالت"], "https://www.sahamedalat.ir"),
    (["مالیات", "اظهارنامه", "مودیان", "مالیاتی", "استرداد مالیات"], "https://my.tax.gov.ir"),
    (["کارت سوخت", "سوخت"], "https://fcp.niopdc.ir"),
    (["گذرنامه", "نظام وظیفه", "سخا", "پلیس من"], "https://sakha.epolice.ir"),
    (["حج", "عتبات", "عمره"], "https://my.haj.ir"),
    (["ثبت احوال", "شناسنامه", "کارت ملی"], "https://ncr.ir"),
    (["ثنا", "ابلاغیه", "قوه قضاییه", "عدل ایران"], "https://adliran.ir"),
]

SECTIONS = {
    "important": {
        "file": DATA_DIR / "important.json",
        "sources": [],
    },
    "cafenet": {
        "file": DATA_DIR / "cafenet.json",
        "sources": [
            {"type": "telegram", "name": "تلگرام کافی‌نت منیجر", "url": "https://t.me/s/CoffeenetManager"},
            {"type": "telegram", "name": "تلگرام اخبار کافی‌نت", "url": "https://t.me/s/akhbar_cafenet"},
            {"type": "telegram", "name": "تلگرام نرخ‌نامه", "url": "https://t.me/s/nerkh_net"},
            {"type": "telegram", "name": "تلگرام ارتباط با ادمین‌ها", "url": "https://t.me/s/ertebat_ba_adminhaa2"},
            {"type": "rss", "name": "دستیار کافی‌نت", "url": "https://onlinecofe.ir/news/feed/"},
            {"type": "rss", "name": "کافی نتی", "url": "https://cafeneti.com/feed/"},
            {"type": "rss", "name": "کافی نت آنلاین", "url": "https://cofeeenet.ir/feed/"},
        ],
    },
    "cars": {
        "file": DATA_DIR / "cars.json",
        "sources": [
            {"type": "telegram", "name": "تلگرام ثبت‌نام خودرو", "url": "https://t.me/s/sabtnamkh0dro"},
        ],
    },
    "exams": {
        "file": DATA_DIR / "exams.json",
        "sources": [
            {"type": "telegram", "name": "تلگرام اخبار آموزش و پرورش", "url": "https://t.me/s/madaras_da"},
            {"type": "telegram", "name": "تلگرام استخدامی", "url": "https://t.me/s/eestekhdam_com"},
        ],
    },
    "notices": {
        "file": DATA_DIR / "notices.json",
        "sources": [
            {"type": "telegram", "name": "تلگرام مالیاتی", "url": "https://t.me/s/taxpress"},
            {
                "type": "rss",
                "name": "کافی نت آنلاین ثبت‌نام‌ها",
                "url": "https://cofeeenet.ir/category/%d8%a7%d8%ae%d8%a8%d8%a7%d8%b1-%d8%ab%d8%a8%d8%aa-%d9%86%d8%a7%d9%85-%d9%87%d8%a7/feed/",
            },
        ],
    },
}

CHANNEL_TAG_PHRASES = [
    "کانال نرخنامه و اخبار کافی نت",
    "کانال نرخنامه و اخبار کافی‌نت",
    "نرخنامه و اخبار کافی نت",
    "نرخنامه و اخبار کافی‌نت",
    "اخبار کافی نت کشوری",
    "اخبار کافی‌نت کشوری",
    "کانال اخبار کافی نت",
    "کانال اخبار کافی‌نت",
    "کانال نرخ نامه",
    "کانال نرخنامه",
    "کانال استخدامی",
    "کانال استخدام",
    "کانال مالیاتی",
    "کانال مالیات",
    "لطفا به اشتراک بگذارید",
    "لطفاً به اشتراک بگذارید",
    "به اشتراک بگذارید",
]

PERSIAN_MONTHS = {
    "فروردین": 1, "اردیبهشت": 2, "خرداد": 3,
    "تیر": 4, "مرداد": 5, "شهریور": 6,
    "مهر": 7, "آبان": 8, "آذر": 9,
    "دی": 10, "بهمن": 11, "اسفند": 12,
}

MAX_STALE_DAYS = 45


def get_iran_now(dt: datetime | None = None) -> datetime:
    base = dt or datetime.now(timezone.utc)
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    return base.astimezone(IRAN_TZ)


def gregorian_to_jalali(gy: int, gm: int, gd: int) -> tuple[int, int, int]:
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    if gy > 1600:
        jy = 979
        gy -= 1600
    else:
        jy = 0
        gy -= 621
    gy2 = gy + 1 if gm > 2 else gy
    days = (365 * gy) + ((gy2 + 3) // 4) - ((gy2 + 99) // 100) + ((gy2 + 399) // 400) - 80 + gd + g_d_m[gm - 1]
    jy += 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm = 1 + (days // 31)
        jd = 1 + (days % 31)
    else:
        jm = 7 + ((days - 186) // 30)
        jd = 1 + ((days - 186) % 30)
    return jy, jm, jd


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> tuple[int, int, int]:
    if jy > 979:
        gy = 1600
        jy -= 979
    else:
        gy = 621
    days = (365 * jy) + ((jy // 33) * 8) + (((jy % 33) + 3) // 4) + 78 + jd + (
        (jm - 1) * 31 if jm < 7 else ((jm - 7) * 30) + 186
    )
    gy += 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        gy += 100 * ((days - 1) // 36524)
        days = (days - 1) % 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    for gm, month_len in enumerate([31, 29 if (gy % 4 == 0 and (gy % 100 != 0 or gy % 400 == 0)) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], start=1):
        if gd <= month_len:
            return gy, gm, gd
        gd -= month_len
    return gy, 12, gd


def jalali_str_to_ts(jalali_str: str, fallback_ts: int) -> int:
    m = re.match(r"^(\d{4})/(\d{2})/(\d{2})$", jalali_str or "")
    if not m:
        return fallback_ts
    jy, jm, jd = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1300 <= jy <= 1500 and 1 <= jm <= 12 and 1 <= jd <= 31):
        return fallback_ts
    try:
        gy, gm, gd = jalali_to_gregorian(jy, jm, jd)
        dt_ir = datetime(gy, gm, gd, 12, 0, 0, tzinfo=IRAN_TZ)
        return int(dt_ir.timestamp())
    except Exception:
        return fallback_ts


def get_today_jalali_str(dt: datetime | None = None) -> str:
    now_ir = get_iran_now(dt)
    jy, jm, jd = gregorian_to_jalali(now_ir.year, now_ir.month, now_ir.day)
    return f"{jy:04d}/{jm:02d}/{jd:02d}"


def _persian_digits_to_latin(s: str) -> str:
    trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    return s.translate(trans)


def datetime_to_iran_jalali_and_ts(dt_obj: datetime, fallback_ts: int) -> tuple[str, int]:
    if dt_obj.tzinfo is None:
        dt_obj = dt_obj.replace(tzinfo=timezone.utc)
    ir_dt = dt_obj.astimezone(IRAN_TZ)
    jy, jm, jd = gregorian_to_jalali(ir_dt.year, ir_dt.month, ir_dt.day)
    return f"{jy:04d}/{jm:02d}/{jd:02d}", int(ir_dt.timestamp())


def parse_feed_entry_date(entry: dict, fallback_jalali: str, fallback_ts: int) -> tuple[str, int]:
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        st = entry.get(key)
        if st:
            try:
                ts_utc = int(calendar.timegm(st))
                dt_utc = datetime.fromtimestamp(ts_utc, tz=timezone.utc)
                return datetime_to_iran_jalali_and_ts(dt_utc, fallback_ts)
            except Exception:
                pass
    for key in ("published", "updated", "dc_date", "created", "pubDate"):
        raw_val = _persian_digits_to_latin(str(entry.get(key, "") or "").strip())
        if not raw_val:
            continue
        m_j = re.search(r"\b(13\d{2}|14\d{2})[/-](\d{1,2})[/-](\d{1,2})\b", raw_val)
        if m_j:
            jy, jm, jd = int(m_j.group(1)), int(m_j.group(2)), int(m_j.group(3))
            if 1 <= jm <= 12 and 1 <= jd <= 31:
                j_str = f"{jy:04d}/{jm:02d}/{jd:02d}"
                return j_str, jalali_str_to_ts(j_str, fallback_ts)
        try:
            from dateutil import parser as du_parser
            parsed = du_parser.parse(raw_val)
            return datetime_to_iran_jalali_and_ts(parsed, fallback_ts)
        except Exception:
            pass
        m_g = re.search(r"\b(20\d{2}|19\d{2})[/-](\d{1,2})[/-](\d{1,2})\b", raw_val)
        if m_g:
            gy, gm, gd = int(m_g.group(1)), int(m_g.group(2)), int(m_g.group(3))
            if 1 <= gm <= 12 and 1 <= gd <= 31:
                jy, jm, jd = gregorian_to_jalali(gy, gm, gd)
                j_str = f"{jy:04d}/{jm:02d}/{jd:02d}"
                return j_str, jalali_str_to_ts(j_str, fallback_ts)
    return fallback_jalali, fallback_ts


def parse_iso_datetime_str(dt_str: str, fallback_jalali: str, fallback_ts: int) -> tuple[str, int]:
    cleaned = _persian_digits_to_latin((dt_str or "").strip())
    if not cleaned:
        return fallback_jalali, fallback_ts
    try:
        iso_norm = cleaned.replace("Z", "+00:00")
        dt_obj = datetime.fromisoformat(iso_norm)
        return datetime_to_iran_jalali_and_ts(dt_obj, fallback_ts)
    except Exception:
        pass
    try:
        from dateutil import parser as du_parser
        dt_obj = du_parser.parse(cleaned)
        return datetime_to_iran_jalali_and_ts(dt_obj, fallback_ts)
    except Exception:
        return fallback_jalali, fallback_ts


def normalize_date_to_jalali(date_str: str, fallback_str: str) -> str:
    if not date_str:
        return fallback_str
    cleaned = _persian_digits_to_latin(date_str).strip()
    m = re.match(r"^(\d{4})[/-](\d{1,2})[/-](\d{1,2})$", cleaned)
    if not m:
        return fallback_str
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if 1800 <= y <= 2200:
        jy, jm, jd = gregorian_to_jalali(y, mo, d)
        return f"{jy:04d}/{jm:02d}/{jd:02d}"
    if 1300 <= y <= 1500:
        return f"{y:04d}/{mo:02d}/{d:02d}"
    return fallback_str


def is_fresh_news(item_date_jalali: str, text_content: str, today_jalali: str, now_stamp: int) -> bool:
    pub_ts = jalali_str_to_ts(item_date_jalali, now_stamp)
    age_days_pub = (now_stamp - pub_ts) / 86400.0
    if age_days_pub > MAX_STALE_DAYS:
        return False
    return True


def normalize_persian(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\u200c", " ")
    text = text.replace("ي", "ی").replace("ك", "ک").replace("ة", "ه")
    text = re.sub(r"[^\w\s\u0600-\u06FF]", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def is_ad_or_promo(title: str, summary: str, full_text: str = "") -> bool:
    combined = f"{title} {summary} {full_text}"
    lat = _persian_digits_to_latin(combined)
    norm = normalize_persian(lat)
    if any(normalize_persian(bad) in norm for bad in STRICT_EXCLUDE_KEYWORDS):
        return True
    promo_patterns = [
        r"همکاران\s+در\s+صنف",
        r"سود\s+بیشتر\s+انواع\s+مدل",
        r"پاداش\s+معرفی",
        r"امکان\s+استخدام\s+و\s+همکاری",
        r"تخفیف\s+خیلی\s+ویژه\s+به\s+دوستان\s+همکار",
        r"(?:شماره\s*تماس|تماس\s*با\s*ما|تلفن\s*تماس|سفارش|پشتیبانی)\s*[:\s]*09\d{9}",
        r"آدرس\s*[:\s]*[^\n]{5,80}\b09\d{9}\b",
    ]
    for pat in promo_patterns:
        if re.search(pat, lat, flags=re.IGNORECASE):
            return True
    weather_patterns = [
        r"هشدار\s+هواشناسی",
        r"پایداری\s+جو\s+و\s+عدم\s+وزش\s+باد",
        r"آلودگی\s+هوا\s+افزایش",
    ]
    for wpat in weather_patterns:
        if re.search(wpat, lat, flags=re.IGNORECASE):
            return True
    return False


def strip_channel_promos(text: str) -> str:
    if not text:
        return ""
    text = re.sub(
        r"(?:کانال\s+)?نرخنامه\s+و\s+اخبار\s+کافی\s*[‌\s]?نت[^\n\.!؟]{0,90}(?:[\.!؟]|$)",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\|?\s*لطف[ااً]?\s*به\s*اشتراک\s*بگذارید[^\n\.!؟]{0,80}(?:[\.!؟]|$)",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"اخبار\s+کافی\s*[‌\s]?نت\s+کشوری[^\n\.!؟]{0,40}(?:[\.!؟]|$)",
        "",
        text,
        flags=re.IGNORECASE,
    )
    for phrase in CHANNEL_TAG_PHRASES:
        text = re.sub(re.escape(phrase), "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*\|\s*(?:نت\s*کشوری|کشوری|کانال[^\n|]{0,40})?\s*\|?\s*", " ", text)
    text = re.sub(r"\s*\|\s*", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"(?:[\.\-–—|]+\s*)+$", "", text).strip()
    if text and not text.endswith((".", "!", "؟", ":", "»", ")")):
        if len(text.split()[-1]) <= 2 and "." in text:
            text = text.rsplit(".", 1)[0].strip()
    return text


def smart_truncate(text: str, max_len: int) -> str:
    if not text:
        return ""
    text = text.strip()
    if len(text) <= max_len:
        return text
    cut = text[:max_len].rstrip()
    if len(text) > max_len and text[max_len] not in (" ", "\n", "،", ".", "؛", ":", "!", "؟", ")", "»"):
        last_space = cut.rfind(" ")
        if last_space >= int(max_len * 0.55):
            cut = cut[:last_space].rstrip()
    cut = cut.rstrip("\u200c .،:؛-–—(")
    dangling_words = {"و", "در", "به", "از", "تا", "با", "برای", "که", "را", "این", "آن", "سامانه", "لینک"}
    words = cut.split()
    while len(words) > 4 and words[-1] in dangling_words:
        words.pop()
    cut = " ".join(words).rstrip("\u200c .،:؛-–—(")
    return cut + "..."


def clean_dangling_phrases(text: str) -> str:
    if not text:
        return ""
    patterns = [
        r"(?:لینک\s+سامانه|آدرس\s+سامانه|ورود\s+به\s+سامانه|از\s+طریق\s+سامانه)\s*[:：\-–—]?\s*$",
        r"(?:مشاهده\s+جزئیات|اطلاعات\s+بیشتر|جزئیات\s+بیشتر)\s*[:：\-–—]?\s*$",
    ]
    for pat in patterns:
        text = re.sub(pat, "", text, flags=re.IGNORECASE).strip()
    return text.rstrip(" :؛،-–—")


def extract_deadline_info(text: str) -> str:
    if not text:
        return ""
    m_range = re.search(
        r"(?:از|مهلت|زمان)[^\.،؛\n]{0,35}?(\d{1,2}\s+(?:فروردین|اردیبهشت|خرداد|تیر|مرداد|شهریور|مهر|آبان|آذر|دی|بهمن|اسفند)(?:\s+\d{4})?\s*(?:لغایت|تا)\s*\d{1,2}\s+(?:فروردین|اردیبهشت|خرداد|تیر|مرداد|شهریور|مهر|آبان|آذر|دی|بهمن|اسفند)(?:\s+\d{4})?)",
        text,
    )
    if m_range:
        return re.sub(r"\s+", " ", m_range.group(1)).strip()

    m_num_range = re.search(
        r"(\d{4}/\d{1,2}/\d{1,2}\s*(?:لغایت|تا)\s*\d{4}/\d{1,2}/\d{1,2})",
        text,
    )
    if m_num_range:
        return re.sub(r"\s+", " ", m_num_range.group(1)).strip()

    m_until = re.search(
        r"((?:مهلت|پایان مهلت|آخرین مهلت)[^\.،؛\n]{0,25}?(?:تا|لغایت)\s*\d{1,2}\s+(?:فروردین|اردیبهشت|خرداد|تیر|مرداد|شهریور|مهر|آبان|آذر|دی|بهمن|اسفند)(?:\s+\d{4})?)",
        text,
    )
    if m_until:
        return re.sub(r"\s+", " ", m_until.group(1)).strip()

    m_end_month = re.search(
        r"((?:مهلت|پایان مهلت|آخرین مهلت)[^\.،؛\n]{0,25}?پایان\s+(?:فروردین|اردیبهشت|خرداد|تیر|مرداد|شهریور|مهر|آبان|آذر|دی|بهمن|اسفند)(?:\s+\d{4})?)",
        text,
    )
    if m_end_month:
        return re.sub(r"\s+", " ", m_end_month.group(1)).strip()

    return ""


PORTAL_DISPLAY_NAMES = {
    "https://esale.ikco.ir": "فروش اینترنتی ایران‌خودرو",
    "https://saipa.iranecar.com": "فروش اینترنتی سایپا",
    "https://bahman.iranecar.com": "فروش اینترنتی بهمن‌موتور",
    "https://customer.kermanmotor.com": "پرتال مشتریان کرمان‌موتور",
    "https://mvm.iranecar.com": "فروش اینترنتی مدیران‌خودرو",
    "https://salecars.ir": "سامانه یکپارچه خودروهای وارداتی",
    "https://saleauto.ir": "سامانه یکپارچه عرضه خودرو",
    "https://nnhk.ir": "سامانه نوسازی ناوگان و اسقاط",
    "https://nobatdehi.epolice.ir": "سامانه نوبت‌دهی تعویض پلاک",
    "https://reg.pnu.ac.ir": "سامانه جامع دانشگاه پیام‌نور",
    "https://monada.iau.ir": "سامانه منادا (دانشگاه آزاد)",
    "https://azmoon.org": "مرکز سنجش و پذیرش دانشگاه آزاد",
    "https://my.sanjesh.org": "درگاه جامع سازمان سنجش",
    "https://my.medu.ir": "پنجره واحد خدمات آموزش و پرورش (مای‌مدیو)",
    "https://hemayat.mcls.gov.ir": "سامانه حمایت معیشتی و کالابرگ",
    "https://www.sejam.ir": "سامانه سجام",
    "https://www.sahamedalat.ir": "درگاه سهام عدالت",
    "https://my.tax.gov.ir": "درگاه ملی خدمات مالیاتی",
    "https://fcp.niopdc.ir": "سامانه درخواست کارت سوخت",
    "https://sakha.epolice.ir": "درگاه خدمات الکترونیک انتظامی (سخا)",
    "https://my.haj.ir": "پنجره واحد خدمات سازمان حج و زیارت",
    "https://ncr.ir": "سازمان ثبت احوال کشور",
    "https://adliran.ir": "سامانه عدل ایران (ثنا)",
}


def get_portal_display_name(reg_url: str) -> str:
    if not reg_url:
        return ""
    clean_u = reg_url.rstrip("/")
    for k, v in PORTAL_DISPLAY_NAMES.items():
        if clean_u.startswith(k.rstrip("/")):
            return v
    try:
        host = urlparse(reg_url).netloc.lower().replace("www.", "")
        return f"سامانه ({host})" if host else ""
    except Exception:
        return ""


def extract_requirements_list(text: str) -> list[str]:
    if not text:
        return []
    lat = _persian_digits_to_latin(text)
    norm = normalize_persian(lat)
    reqs: list[str] = []

    checks = [
        (["حساب وکالتی", "وکالتی کردن", "وکالتی"], "نیاز به حساب وکالتی"),
        (["طرح جوانی جمعیت", "مادران", "فرزند دوم"], "شامل طرح حمایت از خانواده و جوانی جمعیت"),
        (["خودرو فرسوده", "طرح فرسوده", "اسقاط"], "شامل طرح جایگزینی خودروهای فرسوده"),
        (["گواهینامه رانندگی", "دارا بودن گواهینامه"], "داشتن گواهینامه معتبر"),
        (["پلاک فعال", "عدم داشتن پلاک"], "بررسی وضعیت پلاک انتظامی فعال"),
        (["کارت ملی", "شناسنامه", "مدارک هویتی"], "مدارک هویتی (کارت ملی و شناسنامه)"),
        (["کد سخا", "نظام وظیفه", "پایان خدمت", "معافیت تحصیلی"], "تعیین وضعیت نظام وظیفه / کد سخا"),
        (["معدل", "ریزنمرات", "مدرک تحصیلی", "دانشنامه"], "مدرک تحصیلی و معدل"),
        (["سیم کارت به نام", "سیم‌کارت به نام", "شماره همراه به نام"], "سیم‌کارت به نام شخص متقاضی"),
        (["کد پستی", "تاییدیه کد پستی", "سامانه املاک"], "کد پستی معتبر / ثبت در سامانه املاک"),
        (["سجام", "کد بورسی"], "ثبت‌نام در سامانه سجام"),
        (["اظهارنامه", "تبصره ماده 100", "تبصره 100"], "ارائه اظهارنامه / فرم مالیاتی"),
    ]
    for keywords, label in checks:
        if any(normalize_persian(kw) in norm for kw in keywords):
            if label not in reqs:
                reqs.append(label)

    m_amount = re.search(
        r"((?:مبلغ|وجوه|مسدودی|بلوکه|هزینه ثبت[\s‌]?نام)[^\.،؛\n]{0,30}?\d[\d,\.]{1,15}\s*(?:میلیون\s+تومان|تومان|ریال))",
        lat,
    )
    if m_amount:
        amt_clean = re.sub(r"\s+", " ", m_amount.group(1)).strip()
        if len(amt_clean) <= 65:
            reqs.append(amt_clean)

    return reqs[:4]


def is_deadline_expired(deadline_str: str, today_jalali: str, now_stamp: int) -> bool:
    if not deadline_str:
        return False
    lat = _persian_digits_to_latin(deadline_str)
    cur_y = int(today_jalali.split("/")[0]) if "/" in today_jalali else 1405
    cur_m = int(today_jalali.split("/")[1]) if "/" in today_jalali else 1

    num_dates = re.findall(r"\b(13\d{2}|14\d{2})[/-](\d{1,2})[/-](\d{1,2})\b", lat)
    if num_dates:
        jy, jm, jd = int(num_dates[-1][0]), int(num_dates[-1][1]), int(num_dates[-1][2])
        if 1 <= jm <= 12 and 1 <= jd <= 31:
            end_j = f"{jy:04d}/{jm:02d}/{jd:02d}"
            end_ts = jalali_str_to_ts(end_j, now_stamp) + 86399
            return now_stamp > end_ts

    word_dates = []
    for m_name, m_num in PERSIAN_MONTHS.items():
        for m_p in re.finditer(rf"\b(\d{{1,2}})\s+{re.escape(m_name)}(?:\s+(13\d{{2}}|14\d{{2}}))?\b", lat):
            jd = int(m_p.group(1))
            jy = int(m_p.group(2)) if m_p.group(2) else (cur_y - 1 if m_num - cur_m > 6 else cur_y)
            if 1 <= jd <= 31:
                word_dates.append((m_p.start(), f"{jy:04d}/{m_num:02d}/{jd:02d}"))
    if word_dates:
        word_dates.sort(key=lambda x: x[0])
        end_j = word_dates[-1][1]
        end_ts = jalali_str_to_ts(end_j, now_stamp) + 86399
        return now_stamp > end_ts

    return False


def is_today_item(item_date: str, today_jalali: str) -> bool:
    return bool(item_date and today_jalali and item_date.strip() == today_jalali.strip())


def compute_priority_score(
    item_type: str,
    deadline_str: str,
    reg_url: str,
    reqs: list[str],
    is_today: bool,
    expired: bool,
) -> int:
    if expired:
        return 10
    score = 40
    if item_type == "alert":
        score += 25
    elif item_type == "update":
        score += 15
    if deadline_str:
        score += 12
    if reg_url:
        score += 10
    if reqs:
        score += min(8, len(reqs) * 2)
    if is_today:
        score += 5
    return min(100, max(0, score))


def build_customer_copy_text(
    title: str,
    message: str,
    deadline_str: str,
    reqs: list[str],
    reg_url: str,
    portal_name: str,
    date_str: str,
) -> str:
    lines = [f"📢 {title}"]
    if date_str:
        lines.append(f"📅 تاریخ: {date_str}")
    if deadline_str:
        lines.append(f"⏳ مهلت: {deadline_str}")
    if reqs:
        lines.append("📋 شرایط و مدارک:")
        for r in reqs:
            lines.append(f"• {r}")
    if message and message.strip() != title.strip():
        lines.append("")
        lines.append(message.strip())
    if reg_url:
        label = portal_name or "سامانه مربوطه"
        lines.append(f"\n🔗 {label}:\n{reg_url}")
    return "\n".join(lines).strip()


def write_manifest(updated_jalali: str, section_items: dict[str, list[dict]]) -> None:
    sec_summary = {}
    for sec_key, items in section_items.items():
        capped = items[:MAX_ITEMS_PER_SECTION]
        total_items = len(capped)
        total_pages = max(1, math.ceil(total_items / PAGE_SIZE)) if total_items > 0 else 1
        today_cnt = sum(1 for it in capped if it.get("is_today"))
        active_cnt = sum(1 for it in capped if not it.get("is_expired"))
        sec_summary[sec_key] = {
            "file": f"{sec_key}.json",
            "total_items": total_items,
            "total_pages": total_pages,
            "today_items": today_cnt,
            "active_items": active_cnt,
        }
    manifest = {
        "version": 31,
        "updated_at": updated_jalali,
        "page_size": PAGE_SIZE,
        "max_pages": MAX_PAGES,
        "sections": sec_summary,
    }
    (DATA_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def detect_badge_label(title: str, summary: str, item_type: str, expired: bool = False) -> str:
    if expired:
        return "پایان مهلت"
    norm = normalize_persian(f"{title} {summary}")
    if any(k in norm for k in ["تمدید مهلت", "تمدید شد", "تمدید ثبت نام"]):
        return "تمدید مهلت"
    if any(k in norm for k in ["اعلام نتایج", "نتایج اولیه", "نتایج نهایی", "کارنامه"]):
        return "اعلام نتایج"
    if any(k in norm for k in ["کارت ورود به جلسه", "دریافت کارت"]):
        return "دریافت کارت"
    if any(k in norm for k in ["مزایده", "فروش فوری", "پیش فروش", "فروش فوق العاده", "حساب وکالتی", "حواله"]):
        return "فروش / مزایده"
    if any(k in norm for k in ["آغاز ثبت نام", "شروع ثبت نام", "ثبت نام", "ثبتنام", "نام نویسی"]):
        return "شروع ثبت‌نام"
    if item_type == "alert" or any(k in norm for k in ["فوری", "هشدار", "مهم", "لغو"]):
        return "اطلاعیه مهم"
    return "اطلاعیه"


def strip_inline_links_and_hashtags(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"https?://\S+", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\bwww\.[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:/\S*)?", "", text, flags=re.IGNORECASE)
    tlds = r"(?:ir|com|org|net|gov|ac|edu|info|biz|me|io|co|app|site|online|store)"
    text = re.sub(
        rf"(?:[a-z0-9-]+\.)+[a-z0-9-]+\.{tlds}(?:\.[a-z]{2,3})?(?:/[^\s،؛:)!؟\]]*)?",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"#[^\s،؛:)!؟\]]+", " ", text)
    text = text.replace("#", " ")
    text = re.sub(r"\s+([،؛:.!؟])", r"\1", text)
    text = re.sub(r"([،؛:])\s*([،؛:])", r"\1", text)
    text = re.sub(r"\s{2,}", " ", text).strip()
    return text


def clean_text_content(raw: str, max_len: int = DEFAULT_SUMMARY_LEN, strip_links_and_tags_text: bool = False) -> str:
    if not raw:
        return ""
    text = html_lib.unescape(raw)
    text = re.sub(r"<i\b[^>]*>.*?</i>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<i\b[^>]*>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"</i\s*>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"class\s*=\s*[\"']?emoji[\"']?[^>]*", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"style\s*=\s*[\"']?background-image\s*:[^\"']*\)?", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"background-image\s*:\s*url\([^)]*\)?", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"@[A-Za-z0-9_]{3,}", "", text)
    text = re.sub(r"(ادامه مطلب|بیشتر بخوانید|منبع\s*:.*|انتهای پیام.*|عضویت در کانال.*|لینک کانال.*)", "", text)
    text = strip_channel_promos(text)
    text = strip_inline_links_and_hashtags(text)
    text = clean_dangling_phrases(text)
    text = re.sub(r"\s+", " ", text).strip()
    return smart_truncate(text, max_len)


def is_blocked_url(url: str) -> bool:
    if not url:
        return True
    try:
        host = urlparse(url).netloc.lower()
        return any(domain in host for domain in BLOCKED_LINK_DOMAINS)
    except Exception:
        return True


def extract_official_url(raw_text: str) -> str:
    if not raw_text:
        return ""
    for token in raw_text.split():
        cleaned = token.strip("<>\"'().,،؛!؟]").rstrip(").،؛!؟]")
        if cleaned.startswith(("http://", "https://")) and not is_blocked_url(cleaned):
            return cleaned
    return ""


def detect_portal_url(title: str, summary: str, raw_html: str, section_key: str = "") -> str:
    norm_text = normalize_persian(f"{title} {summary}")

    if section_key == "cars" or any(normalize_persian(k) in norm_text for k in ["خودرو", "ایران خودرو", "سایپا", "بهمن موتور", "کرمان موتور", "مدیران خودرو", "فروش فوری", "پیش فروش", "یکپارچه خودرو", "وکالتی"]):
        for keywords, car_url in CAR_PORTAL_RULES:
            if any(normalize_persian(kw) in norm_text for kw in keywords):
                return car_url
        explicit_car = extract_official_url(f"{summary} {raw_html}")
        if explicit_car:
            return explicit_car
        if any(normalize_persian(w) in norm_text for w in ["ثبت نام", "ثبتنام", "فروش فوری", "پیش فروش", "فروش فوق العاده", "یکپارچه", "وکالتی"]):
            return "https://saleauto.ir"
        return ""

    explicit = extract_official_url(f"{summary} {raw_html}")
    if explicit:
        return explicit

    action_words = ["ثبت نام", "ثبتنام", "نام نویسی", "دریافت کارت", "کارت ورود به جلسه", "اعلام نتایج", "فراخوان", "اظهارنامه", "نوبت دهی", "وام", "یارانه", "کالابرگ", "سجام", "سهام عدالت", "کارت سوخت", "ابلاغیه", "ثنا", "فروش فوری", "پیش فروش", "یکپارچه", "وکالتی", "مای مدیو"]
    if not any(normalize_persian(aw) in norm_text for aw in action_words):
        return ""
    for keywords, portal_url in PORTAL_RULES:
        if any(normalize_persian(kw) in norm_text for kw in keywords):
            return portal_url
    return ""


def resolve_best_section(default_sec: str, title: str, summary: str, full_text: str = "") -> str:
    if is_ad_or_promo(title, summary, full_text):
        return ""
    norm = normalize_persian(f"{title} {summary}")
    if not norm:
        return ""

    car_strong = ["ایران خودرو", "سایپا", "پارس خودرو", "بهمن موتور", "مدیران خودرو", "کرمان موتور", "فروش فوری", "پیش فروش", "فروش فوق العاده", "یکپارچه خودرو", "حساب وکالتی", "ثبت نام خودرو", "خودرو وارداتی"]
    if any(normalize_persian(k) in norm for k in car_strong):
        return "cars"

    exam_strong = ["دانشگاه", "پیام نور", "آزاد اسلامی", "کنکور", "سنجش", "کارشناسی", "ارشد", "دکتری", "استخدام", "استخدامی", "کارت ورود به جلسه", "انتخاب رشته", "آموزش و پرورش", "امتحان نهایی", "فرهنگیان", "مای مدیو", "سیدا"]
    if not any(normalize_persian(bad_ex) in norm for bad_ex in EXAMS_EXCLUDE_KEYWORDS):
        if any(normalize_persian(k) in norm for k in exam_strong):
            return "exams"

    if is_section_relevant(default_sec, title, summary, full_text):
        return default_sec

    for candidate in ("cafenet", "cars", "exams", "notices"):
        if is_section_relevant(candidate, title, summary, full_text):
            return candidate
    return ""


def is_section_relevant(section_key: str, title: str, summary: str, full_text: str = "") -> bool:
    if is_ad_or_promo(title, summary, full_text):
        return False
    norm_text = normalize_persian(f"{title} {summary}")
    if not norm_text:
        return False
    if section_key == "important":
        return any(normalize_persian(kw) in norm_text for kw in IMPORTANT_KEYWORDS)
    if section_key == "cafenet":
        return any(normalize_persian(kw) in norm_text for kw in CAFENET_CORE_KEYWORDS)
    if section_key == "cars":
        return any(normalize_persian(kw) in norm_text for kw in CARS_CORE_KEYWORDS)
    if section_key == "exams":
        if any(normalize_persian(bad_ex) in norm_text for bad_ex in EXAMS_EXCLUDE_KEYWORDS):
            return False
        has_action = any(normalize_persian(kw) in norm_text for kw in EXAMS_ACTION_OR_EXAM_KEYWORDS)
        has_subj = any(normalize_persian(kw) in norm_text for kw in EXAMS_SUBJECT_KEYWORDS)
        return has_action or has_subj
    if section_key == "notices":
        return any(normalize_persian(kw) in norm_text for kw in NOTICES_CORE_KEYWORDS)
    return False


def is_important_item(title: str, summary: str, item_type: str, expired: bool = False) -> bool:
    if expired or is_ad_or_promo(title, summary):
        return False
    if item_type == "alert":
        return True
    norm_text = normalize_persian(f"{title} {summary}")
    return any(normalize_persian(kw) in norm_text for kw in IMPORTANT_KEYWORDS)


def detect_type(title: str, summary: str) -> str:
    norm_text = normalize_persian(f"{title} {summary}")
    if any(k in norm_text for k in ["فوری", "لغو", "تمدید", "هشدار", "پایان مهلت", "آخرین مهلت", "اطلاعیه مهم"]):
        return "alert"
    if any(k in norm_text for k in ["ثبت نام", "نام نویسی", "آغاز", "شروع", "اعلام نتایج", "فراخوان", "فروش فوری", "پیش فروش", "فروش فوق العاده", "وکالتی"]):
        return "update"
    return "info"


def make_id(seed: str) -> int:
    digest = hashlib.md5(seed.encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def find_matching_title(norm_title: str, seen_title_map: dict[str, dict]) -> dict | None:
    if norm_title in seen_title_map:
        return seen_title_map[norm_title]
    words_a = set(norm_title.split())
    if len(words_a) >= 5:
        for existing_norm, item_ref in seen_title_map.items():
            words_b = set(existing_norm.split())
            if words_b:
                overlap = len(words_a & words_b) / min(len(words_a), len(words_b))
                if overlap >= 0.92:
                    return item_ref
    return None


def merge_duplicate_item(existing: dict, new_summary: str, new_full: str, new_reg_url: str, new_deadline: str, new_reqs: list[str]) -> None:
    if len(new_summary) > len(existing.get("message", "")) + 30:
        existing["message"] = new_summary
    if len(new_full) > len(existing.get("full_text", "")) + 30:
        existing["full_text"] = new_full
    if new_reg_url and not existing.get("reg_url"):
        existing["reg_url"] = new_reg_url
        p_name = get_portal_display_name(new_reg_url)
        if p_name:
            existing["portal_name"] = p_name
    if new_deadline and not existing.get("deadline"):
        existing["deadline"] = new_deadline
    if new_reqs:
        merged_reqs = list(existing.get("requirements", []))
        for r in new_reqs:
            if r not in merged_reqs:
                merged_reqs.append(r)
        if merged_reqs:
            existing["requirements"] = merged_reqs[:4]


def load_json_data(path: Path):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []


def strip_leading_title_from_body(title: str, body: str) -> str:
    if not title or not body:
        return body
    clean_t = title[:-3].strip() if title.endswith("...") else title.strip()
    if clean_t and body.startswith(clean_t):
        rest = body[len(clean_t):].lstrip(" .،:؛-–—\n")
        if len(rest) >= 25:
            return rest
    t_words = clean_t.split()
    b_words = body.split()
    if len(t_words) >= 5 and len(b_words) > len(t_words) + 4:
        norm_t_prefix = normalize_persian(" ".join(t_words))
        norm_b_prefix = normalize_persian(" ".join(b_words[:len(t_words)]))
        if norm_t_prefix == norm_b_prefix:
            rest = " ".join(b_words[len(t_words):]).lstrip(" .،:؛-–—\n")
            if len(rest) >= 25:
                return rest
    return body


def build_clean_title_and_summary(raw_block: str, is_estekhdam: bool = False) -> tuple[str, str, str]:
    clean_full = clean_text_content(raw_block, max_len=DEFAULT_FULL_LEN, strip_links_and_tags_text=is_estekhdam)
    if not clean_full or len(clean_full) < 8:
        return "", "", ""
    parts = re.split(r"<br\s*/?>|\n", raw_block)
    cleaned_parts = [
        clean_text_content(p, max_len=160, strip_links_and_tags_text=is_estekhdam)
        for p in parts
    ]
    cleaned_parts = [p for p in cleaned_parts if p and len(p) >= 4 and not p.startswith(("<i", "class=", "style="))]
    title = cleaned_parts[0] if cleaned_parts else smart_truncate(clean_full, 115)
    if len(title) > 120:
        title = smart_truncate(title, 118)
    raw_summary = clean_text_content(raw_block, max_len=DEFAULT_SUMMARY_LEN, strip_links_and_tags_text=is_estekhdam)
    summary = strip_leading_title_from_body(title, raw_summary)
    return title, summary, clean_full


def parse_telegram_channel(url: str, fallback_jalali: str, fallback_ts: int) -> list[dict]:
    is_estekhdam = "eestekhdam" in url.lower()
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        page_html = resp.read().decode("utf-8", errors="ignore")
    text_matches = list(re.finditer(
        r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
        page_html,
        flags=re.DOTALL,
    ))
    entries = []
    for idx_m, tm_obj in enumerate(text_matches[-30:]):
        raw_block = tm_obj.group(1)
        start_pos = tm_obj.end()
        next_start = text_matches[text_matches.index(tm_obj) + 1].start() if text_matches.index(tm_obj) + 1 < len(text_matches) else len(page_html)
        window_html = page_html[start_pos:next_start]
        time_m = re.search(r'<time[^>]*datetime="([^"]+)"', window_html)
        dt_str = time_m.group(1) if time_m else ""
        item_jalali, item_ts = parse_iso_datetime_str(dt_str, fallback_jalali, fallback_ts - (30 - idx_m))
        title, summary, full_text = build_clean_title_and_summary(raw_block, is_estekhdam=is_estekhdam)
        if not title or not summary:
            continue
        entries.append({
            "title": title,
            "summary": summary,
            "full_text": full_text,
            "raw_html": raw_block,
            "date": item_jalali,
            "ts": item_ts,
        })
    return list(reversed(entries))


def fetch_source(section_key: str, source: dict, fallback_jalali: str, fallback_ts: int) -> tuple[str, str, list[dict]]:
    try:
        if source.get("type") == "telegram":
            entries = parse_telegram_channel(source["url"], fallback_jalali, fallback_ts)
            return section_key, source["name"], entries
        feed = feedparser.parse(source["url"])
        entries = []
        for i, e in enumerate(getattr(feed, "entries", [])):
            raw_html = str(e.get("summary", "") or e.get("description", "") or e.get("content", [{}])[0].get("value", "") if isinstance(e.get("content"), list) and e.get("content") else (e.get("summary", "") or e.get("description", "")))
            title_clean = clean_text_content(str(e.get("title", "")), max_len=130)
            summary_clean = clean_text_content(raw_html, max_len=DEFAULT_SUMMARY_LEN)
            full_clean = clean_text_content(raw_html, max_len=DEFAULT_FULL_LEN)
            item_jalali, item_ts = parse_feed_entry_date(dict(e), fallback_jalali, fallback_ts - i)
            entries.append({
                "title": title_clean,
                "summary": summary_clean,
                "full_text": full_clean,
                "raw_html": raw_html,
                "date": item_jalali,
                "ts": item_ts,
            })
        return section_key, source["name"], entries
    except Exception as e:
        print(f"[{section_key}] خطا در {source['name']}: {e}")
        return section_key, source["name"], []


def write_paginated_section(sec_key: str, base_file: Path, items: list[dict], updated_jalali: str) -> None:
    capped_items = items[:MAX_ITEMS_PER_SECTION]
    total_items = len(capped_items)
    total_pages = max(1, math.ceil(total_items / PAGE_SIZE)) if total_items > 0 else 1

    for p in range(1, MAX_PAGES + 1):
        start_idx = (p - 1) * PAGE_SIZE
        end_idx = start_idx + PAGE_SIZE
        page_items = capped_items[start_idx:end_idx]
        next_page_file = f"{sec_key}_p{p + 1}.json" if p < total_pages else ""
        page_payload = {
            "section": sec_key,
            "updated_at": updated_jalali,
            "page": p,
            "page_size": PAGE_SIZE,
            "max_pages": MAX_PAGES,
            "total_items": total_items,
            "total_pages": total_pages,
            "has_more": p < total_pages,
            "next_page": (p + 1) if p < total_pages else None,
            "next_file": next_page_file,
            "items": page_items,
        }
        target_path = base_file if p == 1 else base_file.with_name(f"{sec_key}_p{p}.json")
        target_path.write_text(
            json.dumps(page_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    now_ir = get_iran_now()
    now_stamp = int(now_ir.timestamp())
    today_jalali = get_today_jalali_str(now_ir)
    section_items: dict[str, list[dict]] = {}
    seen_ids: dict[str, set[int]] = {}
    global_seen_titles: dict[str, dict] = {}

    for sec_key in SECTIONS:
        section_items[sec_key] = []
        seen_ids[sec_key] = set()

    for sec_key, cfg in SECTIONS.items():
        if sec_key == "important":
            continue

        raw_items = []
        for p in range(1, MAX_PAGES + 1):
            p_path = cfg["file"] if p == 1 else cfg["file"].with_name(f"{sec_key}_p{p}.json")
            raw_data = load_json_data(p_path)
            if isinstance(raw_data, dict):
                if isinstance(raw_data.get("items"), list):
                    raw_items.extend(raw_data["items"])
                if p == 1 and isinstance(raw_data.get("pages"), dict):
                    for pk in sorted(raw_data["pages"].keys(), key=lambda k: int(k) if str(k).isdigit() else 999):
                        if pk != "1" and isinstance(raw_data["pages"][pk], list):
                            raw_items.extend(raw_data["pages"][pk])
            elif isinstance(raw_data, list):
                raw_items.extend(raw_data)

        for x in raw_items:
            raw_t = str(x.get("title", "")).rstrip(".")
            t = clean_text_content(raw_t, max_len=120)
            raw_msg = str(x.get("full_text") or x.get("message") or "")
            is_est = ("e-estekhdam" in raw_msg.lower()) or ("eestekhdam" in raw_msg.lower())
            m = strip_leading_title_from_body(t, clean_text_content(raw_msg, max_len=DEFAULT_SUMMARY_LEN, strip_links_and_tags_text=is_est))
            full_m = clean_text_content(raw_msg, max_len=DEFAULT_FULL_LEN, strip_links_and_tags_text=is_est)
            item_date = normalize_date_to_jalali(str(x.get("date", "")), today_jalali)
            best_sec = resolve_best_section(sec_key, t, m, full_m)
            if not best_sec:
                continue
            if not is_fresh_news(item_date, f"{t} {full_m}", today_jalali, now_stamp):
                continue
            norm_t = normalize_persian(t)
            if not norm_t:
                continue
            existing_reg = detect_portal_url(t, m, raw_msg, section_key=best_sec)
            if not existing_reg:
                cand_reg = str(x.get("reg_url", "")).strip()
                if cand_reg and not is_blocked_url(cand_reg):
                    existing_reg = cand_reg
            deadline_str = extract_deadline_info(f"{t} {full_m}")
            reqs_list = extract_requirements_list(f"{t} {full_m}")
            matched_existing = find_matching_title(norm_t, global_seen_titles)
            if matched_existing is not None:
                merge_duplicate_item(matched_existing, m, full_m, existing_reg, deadline_str, reqs_list)
                continue
            item_id = int(x.get("id", make_id(norm_t)))
            if item_id in seen_ids[best_sec]:
                continue
            order_ts = int(x.get("_order") or jalali_str_to_ts(item_date, now_stamp))
            expired = is_deadline_expired(deadline_str, today_jalali, now_stamp)
            item_type = "info" if expired else detect_type(t, m)
            cleaned_item = {
                "id": item_id,
                "type": item_type,
                "badge": detect_badge_label(t, m, item_type, expired=expired),
                "is_expired": expired,
                "category": best_sec,
                "title": t,
                "message": m,
                "full_text": full_m,
                "date": item_date,
                "_order": order_ts,
            }
            if deadline_str:
                cleaned_item["deadline"] = deadline_str
            if reqs_list:
                cleaned_item["requirements"] = reqs_list
            if existing_reg:
                cleaned_item["reg_url"] = existing_reg
                p_name = get_portal_display_name(existing_reg)
                if p_name:
                    cleaned_item["portal_name"] = p_name
            section_items[best_sec].append(cleaned_item)
            seen_ids[best_sec].add(item_id)
            global_seen_titles[norm_t] = cleaned_item

    futures = []
    with ThreadPoolExecutor(max_workers=12) as executor:
        for sec_key, cfg in SECTIONS.items():
            for src in cfg["sources"]:
                futures.append(executor.submit(fetch_source, sec_key, src, today_jalali, now_stamp))
        for idx, fut in enumerate(as_completed(futures)):
            sec_key, src_name, entries = fut.result()
            added = 0
            merged_cnt = 0
            sample_dates = []
            for entry in entries:
                is_est = "e-estekhdam" in (src_name.lower() + " " + str(entry.get("summary", "")).lower())
                title = clean_text_content(str(entry.get("title", "")), max_len=130, strip_links_and_tags_text=is_est)
                summary = strip_leading_title_from_body(title, clean_text_content(str(entry.get("summary", "")), max_len=DEFAULT_SUMMARY_LEN, strip_links_and_tags_text=is_est))
                full_text = clean_text_content(str(entry.get("full_text") or summary), max_len=DEFAULT_FULL_LEN, strip_links_and_tags_text=is_est)
                raw_html = str(entry.get("raw_html", ""))
                item_date = normalize_date_to_jalali(str(entry.get("date", "")), today_jalali)
                if not title:
                    continue
                target_sec = resolve_best_section(sec_key, title, summary, full_text)
                if not target_sec:
                    continue
                if not is_fresh_news(item_date, f"{title} {full_text}", today_jalali, now_stamp):
                    continue
                norm_title = normalize_persian(title)
                if not norm_title:
                    continue
                reg_url = detect_portal_url(title, summary, raw_html, section_key=target_sec)
                deadline_str = extract_deadline_info(f"{title} {full_text}")
                reqs_list = extract_requirements_list(f"{title} {full_text}")
                matched_existing = find_matching_title(norm_title, global_seen_titles)
                if matched_existing is not None:
                    merge_duplicate_item(matched_existing, summary or title, full_text or summary or title, reg_url, deadline_str, reqs_list)
                    merged_cnt += 1
                    continue
                item_id = make_id(norm_title)
                if item_id in seen_ids[target_sec]:
                    continue
                item_ts = int(entry.get("ts") or jalali_str_to_ts(item_date, now_stamp - idx))
                expired = is_deadline_expired(deadline_str, today_jalali, now_stamp)
                item_type = "info" if expired else detect_type(title, summary)
                item_obj = {
                    "id": item_id,
                    "type": item_type,
                    "badge": detect_badge_label(title, summary, item_type, expired=expired),
                    "is_expired": expired,
                    "source_name": src_name,
                    "category": target_sec,
                    "title": title,
                    "message": summary or title,
                    "full_text": full_text or summary or title,
                    "date": item_date,
                    "_order": item_ts,
                }
                if deadline_str:
                    item_obj["deadline"] = deadline_str
                if reqs_list:
                    item_obj["requirements"] = reqs_list
                if reg_url:
                    item_obj["reg_url"] = reg_url
                    p_name = get_portal_display_name(reg_url)
                    if p_name:
                        item_obj["portal_name"] = p_name
                section_items[target_sec].append(item_obj)
                seen_ids[target_sec].add(item_id)
                global_seen_titles[norm_title] = item_obj
                added += 1
                if len(sample_dates) < 3:
                    sample_dates.append(item_date)
            print(f"[{sec_key}] منبع «{src_name}»: {added} اطلاعیه جدید، {merged_cnt} ادغام تکمیلی. (نمونه تاریخ‌ها: {sample_dates})")

    important_candidates = []
    important_seen_ids = set()
    for sec_key in ("cafenet", "cars", "exams", "notices"):
        for item in section_items.get(sec_key, []):
            if item["id"] in important_seen_ids:
                continue
            if is_important_item(item.get("title", ""), item.get("message", ""), item.get("type", "info"), expired=bool(item.get("is_expired", False))):
                imp_copy = dict(item)
                imp_copy["source_section"] = sec_key
                important_candidates.append(imp_copy)
                important_seen_ids.add(item["id"])

    section_items["important"] = important_candidates
    print(f"[important] مجموع خبرهای مهم گلچین‌شده: {len(important_candidates)} مورد.")

    for sec_key, items_list in section_items.items():
        for it in items_list:
            it_date = it.get("date", today_jalali)
            it_today = is_today_item(it_date, today_jalali)
            it_exp = bool(it.get("is_expired", False))
            it_dl = it.get("deadline", "")
            it_reg = it.get("reg_url", "")
            it_portal = it.get("portal_name", "")
            it_reqs = it.get("requirements") or []
            it["is_today"] = it_today
            it["priority_score"] = compute_priority_score(
                it.get("type", "info"), it_dl, it_reg, it_reqs, it_today, it_exp
            )
            it["customer_copy_text"] = build_customer_copy_text(
                it.get("title", ""),
                it.get("message", ""),
                it_dl,
                it_reqs,
                it_reg,
                it_portal,
                it_date,
            )

    for sec_key, cfg in SECTIONS.items():
        sorted_sec = sorted(
            section_items[sec_key],
            key=lambda x: int(x.get("_order", x.get("id", 0))),
            reverse=True,
        )[:MAX_ITEMS_PER_SECTION]
        section_items[sec_key] = sorted_sec
        write_paginated_section(sec_key, cfg["file"], sorted_sec, today_jalali)

    write_manifest(today_jalali, section_items)


if __name__ == "__main__":
    main()
