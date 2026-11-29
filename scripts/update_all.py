from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FuturesTimeoutError
import calendar
import hashlib
import html as html_lib
import json
import math
import re
import time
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
    "کافی نت", "کافی‌نت", "کافی نتی", "نرخ خدمات", "نرخ نامه", "نرخ‌نامه",
    "تعرفه", "تعرفه خدمات", "تعرفه ثبت نام", "ثبت نام", "ثبتنام",
    "نام نویسی", "پیش ثبت نام", "آغاز ثبت نام", "شروع ثبت نام",
    "مهلت ثبت نام", "تمدید ثبت نام", "لینک ثبت نام", "فراخوان",
    "تمدید مهلت", "آخرین مهلت", "پایان مهلت", "مهلت ثبت",
    "اطلاعیه", "بخشنامه", "دستورالعمل", "سامانه", "درگاه", "نوبت دهی",
    "ویرایش", "تکمیل ظرفیت", "ظرفیت",
    "یارانه", "کالابرگ", "کالابرگ الکترونیکی", "دهک", "دهک بندی", "دهک‌بندی",
    "جاماندگان", "اعتراض به دهک", "وام", "وام ازدواج", "وام فرزندآوری",
    "وام ودیعه", "تسهیلات", "سهام عدالت", "حمایتی", "حمایت معیشتی",
    "فیش حقوقی", "بازنشسته", "بازنشستگان", "مستمری", "تامین اجتماعی",
    "بیمه سلامت", "بیمه", "بهزیستی", "کمیته امداد",
    "مالیات", "مالیاتی", "اظهارنامه", "مودیان", "سامانه مودیان",
    "تبصره ماده 100", "تبصره 100", "ارزش افزوده", "پروانه کسب", "مجوز",
    "سجام", "گذرنامه", "پاسپورت", "گواهینامه", "نظام وظیفه", "پایان خدمت",
    "معافیت تحصیلی", "کارت سوخت", "سوخت یار", "سوخت‌یار", "سهمیه سوخت",
    "تعویض پلاک", "پلاک", "معاینه فنی", "طرح ترافیک", "سخا", "پلیس +10",
    "پلیس+10", "دفاتر خدمات الکترونیک", "ثبت احوال", "شناسنامه", "کارت ملی",
    "ابلاغیه", "ثنا", "عدل ایران", "مسکن", "نهضت ملی", "نهضت ملی مسکن",
    "سیم کارت", "اینترنت", "خسارت", "حساب", "بانک", "پرداخت",
    "آغاز", "شروع", "اعلام", "تمدید",
]

CARS_CORE_KEYWORDS = [
    "خودرو", "ماشین", "ایران خودرو", "ایران‌خودرو", "ایرانخودرو",
    "سایپا", "پارس خودرو", "پارس‌خودرو", "بهمن موتور", "بهمن‌موتور",
    "مدیران خودرو", "کرمان موتور", "کرمان‌موتور", "فروش فوری", "پیش فروش",
    "فروش فوق العاده", "فروش فوق‌العاده", "یکپارچه", "قرعه کشی", "قرعه‌کشی",
    "ثبت نام خودرو", "بخشنامه فروش", "مادران", "جوانی جمعیت", "فرسوده",
    "اسقاط", "نوسازی خودرو", "وارداتی", "ثبت نام", "ثبتنام", "تحویل خودرو",
    "تکمیل وجه", "وکالتی", "حساب وکالتی", "قیمت کارخانه", "نوبت دهی",
    "کارت سوخت", "سهمیه سوخت", "تعویض پلاک", "پلاک", "معاینه فنی",
    "طرح ترافیک", "ساینا", "کوییک", "تارا", "دنا", "پژو", "رانا",
    "سورن", "شاهین", "اطلس", "سهند",
]

EXAMS_ACTION_OR_EXAM_KEYWORDS = [
    "ثبت نام", "ثبتنام", "نام نویسی", "پیش ثبت نام", "آغاز ثبت نام",
    "شروع ثبت نام", "مهلت ثبت نام", "تمدید ثبت نام", "تمدید مهلت",
    "مهلت ثبت", "آغاز ثبت", "شروع ثبت", "فراخوان", "کنکور", "سنجش",
    "آزمون", "استخدام", "استخدامی", "دفترچه", "کارت ورود به جلسه",
    "اعلام نتایج", "نتایج", "نتایج اولیه", "نتایج نهایی", "تراز",
    "انتخاب رشته", "ظرفیت", "تکمیل ظرفیت", "کارنامه", "مهمانی", "انتقال",
    "اطلاعیه", "پذیرش", "مصاحبه", "گزینش", "امتیاز", "دعوت به همکاری",
    "آگهی", "امتحانات", "امتحان", "نهایی", "مدارس", "مدرسه",
    "ثبت نام مدارس", "پیش دبستانی", "معلم", "فرهنگیان", "مای مدیو",
    "سیدا", "شاد", "هدایت تحصیلی", "سمپاد", "تیزهوشان", "نمونه دولتی",
    "فنی و حرفه ای", "فنی و حرفه‌ای", "کاردانش",
]

EXAMS_SUBJECT_KEYWORDS = [
    "کنکور", "سنجش", "آزمون", "استخدام", "استخدامی", "کاریابی",
    "دانشگاه", "دانشجو", "فرهنگیان", "آموزش و پرورش", "کارشناسی",
    "ارشد", "دکتری", "ثبت نام", "وزارت علوم", "وزارت بهداشت",
    "فنی و حرفه ای", "فنی و حرفه‌ای", "علمی کاربردی", "آزاد اسلامی",
    "پیام نور", "داوطلب", "تحصیلی", "مدرسه", "مدارس", "پیش دبستانی",
    "دانش آموز", "دانش‌آموز", "معلم", "تربیت معلم", "مای مدیو", "سیدا",
]

EXAMS_EXCLUDE_KEYWORDS = [
    "استقبال از نودانشجویان", "نودانشجویان", "روز دانشجو",
    "پست الکترونیکی من", "مدال های", "مدال‌های", "المپیاد",
    "شورای صنفی", "بسیج دانشجویی", "تغذیه دانشجویی",
]

NOTICES_CORE_KEYWORDS = [
    "اطلاعیه", "فراخوان", "ثبت نام", "ثبتنام", "نام نویسی", "تمدید مهلت",
    "مهلت ثبت", "آغاز ثبت", "شروع ثبت", "اعلام نتایج", "وام", "یارانه",
    "کالابرگ", "دهک", "مالیات", "اظهارنامه", "مودیان", "بیمه", "مسکن",
    "نهضت ملی", "خودرو", "سجام", "سهام عدالت", "نوبت دهی", "ابلاغیه",
    "ثنا", "کارت سوخت", "سامانه", "بخشنامه", "دستورالعمل", "پرداخت",
    "حمایتی", "بازنشسته", "پروانه کسب", "تعرفه",
]

NOTICES_STRONG_KEYWORDS = [
    "مالیات", "مالیاتی", "اظهارنامه", "مودیان", "سامانه مودیان",
    "تبصره ماده 100", "تبصره 100", "ارزش افزوده", "یارانه", "کالابرگ",
    "دهک", "سهام عدالت", "ابلاغیه", "ثنا", "عدل ایران", "بازنشسته",
    "بازنشستگان", "مستمری", "تامین اجتماعی", "بیمه سلامت", "بخشنامه",
    "دستورالعمل", "حمایت معیشتی", "پروانه کسب", "نهضت ملی مسکن",
]

CAFENET_STRONG_KEYWORDS = [
    "کافی نت", "کافی‌نت", "نرخ خدمات", "نرخ نامه", "تعرفه خدمات",
    "تعرفه ثبت نام", "دفاتر خدمات الکترونیک", "پلیس +10", "پلیس+10",
    "کارت سوخت", "سهمیه سوخت", "وام ازدواج", "وام فرزندآوری", "وام ودیعه",
    "نهضت ملی مسکن", "سجام", "گذرنامه", "نظام وظیفه", "تعویض پلاک",
    "اظهارنامه", "کالابرگ", "یارانه",
]

IMPORTANT_KEYWORDS = [
    "فوری", "مهم", "تمدید مهلت", "تمدید ثبت نام", "آخرین مهلت",
    "پایان مهلت", "لغو", "آغاز ثبت نام", "شروع ثبت نام", "اعلام نتایج",
    "کارت ورود به جلسه", "حساب وکالتی", "فروش فوری", "فروش فوق العاده",
    "پیش فروش", "یکپارچه خودرو", "کالابرگ", "یارانه", "سهام عدالت",
    "ابلاغیه", "مالیات", "اظهارنامه", "نرخ خدمات", "تعرفه", "امتحان نهایی",
    "مای مدیو", "کنکور", "استخدامی", "هشدار", "اطلاعیه مهم", "تغییر زمان",
    "اصلاحیه",
]

HIGH_SIGNAL_IMPORTANT_KEYWORDS = [
    "فوری", "مهم", "تمدید مهلت", "تمدید ثبت نام", "آخرین مهلت",
    "پایان مهلت", "لغو", "حساب وکالتی", "فروش فوری", "فروش فوق العاده",
    "یکپارچه خودرو", "کالابرگ", "سهام عدالت", "کنکور", "استخدامی",
    "نرخ خدمات", "تعرفه", "هشدار", "اطلاعیه مهم", "تغییر زمان", "اصلاحیه",
]

STRICT_EXCLUDE_KEYWORDS = [
    "قابل توجه همکاران محترم", "ربات های ویژه ثبت نام", "ربات‌های ویژه ثبت نام",
    "مدیریت مغازه یا دفترکار",
    "تبلیغ", "تبلیغات", "رپورتاژ", "آگهی ویژه", "کد تخفیف",
    "فال", "طالع", "قرعه کشی تلگرام", "قرعه‌کشی تلگرام", "پروکسی", "فیلترشکن",
    "کسب درآمد", "بازاریابی", "پورسانت", "گروه تلگرامی",
    "کانال تلگرامی", "لینک گروه", "لینک کانال", "عضویت در گروه",
    "عضویت در کانال", "جوین شوید", "در کانال ما عضو شوید",
    "هشدار هواشناسی", "هواشناسی", "آلودگی هوا", "افزایش مصاعد", "مصاعد",
    "وزش باد", "پایداری جو",
    "آرای ارود سورن", "ارود سورن", "دستگاه کارآمد", "پیشنهاد عالی برای همکاران",
    "درآمد آسان", "معرفی امکان دریافت", "امکان دریافت پاداش",
    "بلوار وکیل", "مرکز اطلاع رسانی", "مرکز اطلاع‌رسانی",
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
    (["تعویض پلاک", "معاینه فنی", "طرح ترافیک"], "https://nobatdehi.epolice.ir"),
    (["کارت سوخت", "سهمیه سوخت"], "https://fcp.niopdc.ir"),
]

PORTAL_RULES = [
    (["پیام نور", "گلستان پیام نور"], "https://reg.pnu.ac.ir"),
    (["منادا", "نقل و انتقال", "نقل‌وانتقال"], "https://monada.iau.ir"),
    (["دانشگاه آزاد", "آزاد اسلامی"], "https://azmoon.org"),
    (["کنکور", "سنجش", "پزشکی", "آزمون استخدامی", "تخصصی", "دکتری", "کارشناسی ارشد", "کارت ورود به جلسه", "اعلام نتایج"], "https://my.sanjesh.org"),
    (["آموزش و پرورش", "مدارس", "مای مدیو", "my.medu", "سیدا", "هدایت تحصیلی", "پیش دبستانی"], "https://my.medu.ir"),
    (["یارانه", "کالابرگ", "دهک", "حمایتی"], "https://hemayat.mcls.gov.ir"),
    (["سجام"], "https://www.sejam.ir"),
    (["سهام عدالت"], "https://www.sahamedalat.ir"),
    (["مالیات", "اظهارنامه", "مودیان", "مالیاتی", "استرداد مالیات"], "https://my.tax.gov.ir"),
    (["کارت سوخت", "سوخت", "سهمیه سوخت"], "https://fcp.niopdc.ir"),
    (["گذرنامه", "نظام وظیفه", "سخا", "پلیس من", "تعویض پلاک"], "https://sakha.epolice.ir"),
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
            {"type": "telegram", "name": "تلگرام کافی‌نت تهران", "url": "https://t.me/s/cafenet_tehrann"},
            {"type": "telegram", "name": "تلگرام سی‌ان نیوز", "url": "https://t.me/s/CN_news"},
            {"type": "telegram", "name": "تلگرام مستر کافی‌نت", "url": "https://t.me/s/mrcofinet"},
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

CHANNEL_STRIP_TERMS = [
    "CoffeenetManager", "akhbar_cafenet", "nerkh_net", "ertebat_ba_adminhaa2",
    "sabtnamkh0dro", "madaras_da", "eestekhdam_com", "taxpress",
    "cafenet_tehrann", "CN_news", "mrcofinet",
    "کافی نت منیجر", "کافی‌نت منیجر", "اخبار کافی نت", "اخبار کافی‌نت",
    "نرخ نامه کافی نت", "نرخ‌نامه کافی‌نت", "ارتباط با ادمین",
    "ثبت نام خودرو", "ثبت‌نام خودرو", "اخبار آموزش و پرورش",
    "دستیار کافی نت", "دستیار کافی‌نت", "کافی نتی", "کافی نت آنلاین", "کافی‌نت آنلاین",
    "کافی نت تهران", "کافی‌نت تهران", "مستر کافی نت", "مستر کافی‌نت",
    "کانال نرخنامه و اخبار کافی نت", "کانال نرخنامه و اخبار کافی‌نت",
    "نرخنامه و اخبار کافی نت", "نرخنامه و اخبار کافی‌نت",
    "اخبار کافی نت کشوری", "اخبار کافی‌نت کشوری",
    "کانال اخبار کافی نت", "کانال اخبار کافی‌نت",
    "کانال نرخ نامه", "کانال نرخنامه",
    "کانال استخدامی", "کانال استخدام",
    "کانال مالیاتی", "کانال مالیات",
    "کانال رسمی", "کانال ما", "در کانال", "عضو کانال",
    "لطفا به اشتراک بگذارید", "لطفاً به اشتراک بگذارید",
    "به اشتراک بگذارید", "فوروارد فراموش نشود", "ارسال به دوستان",
]

PERSIAN_MONTHS = {
    "فروردین": 1, "اردیبهشت": 2, "خرداد": 3,
    "تیر": 4, "مرداد": 5, "شهریور": 6,
    "مهر": 7, "آبان": 8, "آذر": 9,
    "دی": 10, "بهمن": 11, "اسفند": 12,
}

MAX_STALE_DAYS = 45
HTTP_TIMEOUT = 4
SOURCE_FUTURE_TIMEOUT = 5
SECTION_MAX_SECONDS = 12
MAX_DOWNLOAD_BYTES = 1200 * 1024
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def log(msg: str) -> None:
    print(msg, flush=True)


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
    for gm, month_len in enumerate(
        [31, 29 if (gy % 4 == 0 and (gy % 100 != 0 or gy % 400 == 0)) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31],
        start=1,
    ):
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


def _has_phrase(norm_text: str, phrase: str) -> bool:
    p = normalize_persian(phrase)
    if not p or not norm_text:
        return False
    return bool(re.search(rf"(?:^|\s){re.escape(p)}(?:$|\s)", norm_text))


def _count_matches(norm_text: str, keywords: list[str]) -> int:
    if not norm_text:
        return 0
    return sum(1 for kw in keywords if _has_phrase(norm_text, kw))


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
        r"(?:شماره\s*تماس|تماس\s*با\s*ما|تلفن\s*تماس|تلفن|سفارش|پشتیبانی)\s*[:\s]*0\d{2,10}",
        r"آدرس\s*[:\s]*[^\n]{3,120}(?:تلفن|تماس|بلوار|خیابان|کوچه|0\d{2,10})",
        r"(?:مراجعه\s+نمایید|مراجعه\s+کنید)[^\n\.!؟]{0,80}(?:کانال|ایتا|بله|روبیکا|تلگرام|تلفن|آدرس|کافی)",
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
    lat_text = _persian_digits_to_latin(text)
    lat_text = re.sub(
        r"(?:برای\s+ثبت[\s‌]?نام\s+)?(?:می\s*توانید|میتوانید)\s+به\s+[^\n\.!؟]{0,45}?(?:مراجعه\s+نمایید|مراجعه\s+کنید)[^\n\.!؟]{0,160}(?:[\.!؟]|$)",
        "",
        lat_text,
        flags=re.IGNORECASE,
    )
    lat_text = re.sub(
        r"(?:آدرس\s*(?:کانال\s*)?(?:در\s+)?(?:تلگرام\s*(?:و\s*)?)?(?:ایتا\s*(?:و\s*)?)?(?:بله\s*(?:و\s*)?)?(?:روبیکا\s*)?[:：]?|مرکز\s+اطلاع[\s‌]?رسانی\s+[^\s/،؛:]+|تلفن\s*[:：]?)\s*[^\n\.!؟]{0,140}(?:[\.!؟]|$)",
        "",
        lat_text,
        flags=re.IGNORECASE,
    )
    lat_text = re.sub(r"\b0\d{2,3}[- ]?\d{6,8}\b", "", lat_text)
    text = lat_text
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
    for phrase in CHANNEL_STRIP_TERMS:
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


def detect_portal_url(text: str, section: str) -> str:
    norm = normalize_persian(_persian_digits_to_latin(text or ""))
    if not norm:
        return ""
    if section == "cars":
        for kws, url in CAR_PORTAL_RULES:
            if any(_has_phrase(norm, kw) for kw in kws):
                return url
    for kws, url in PORTAL_RULES:
        if any(_has_phrase(norm, kw) for kw in kws):
            return url
    if section == "cars":
        for kws, url in CAR_PORTAL_RULES:
            if any(_has_phrase(norm, kw) for kw in kws):
                return url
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
        "version": 41,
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
    if any(k in norm for k in ["تمدید مهلت", "تمدید شد", "تمدید ثبت نام", "تمدید ثبتنام"]):
        return "تمدید مهلت"
    if any(k in norm for k in ["اعلام نتایج", "نتایج اولیه", "نتایج نهایی", "کارنامه"]):
        return "اعلام نتایج"
    if any(k in norm for k in ["کارت ورود به جلسه", "دریافت کارت", "نوبت دهی"]):
        return "دریافت کارت / نوبت"
    if any(k in norm for k in ["مزایده", "فروش فوری", "پیش فروش", "فروش فوق العاده", "حساب وکالتی", "حواله", "وام", "کالابرگ", "یارانه"]):
        return "فروش / تسهیلات"
    if any(k in norm for k in ["آغاز ثبت نام", "شروع ثبت نام", "مهلت ثبت نام", "ثبت نام", "ثبتنام", "نام نویسی", "پیش ثبت نام"]):
        return "شروع ثبت‌نام"
    if any(k in norm for k in ["اظهارنامه", "مالیات", "مودیان", "تعرفه", "نرخ نامه"]):
        return "مالیات / تعرفه"
    if item_type == "alert" or any(k in norm for k in ["فوری", "هشدار", "مهم", "لغو"]):
        return "اطلاعیه مهم"
    return "اطلاعیه"


def strip_inline_links_and_hashtags(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"https?://\S+", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\bt\.me/\S+|\btelegram\.me/\S+|\b[a-z0-9_]+bot\b", "", text, flags=re.IGNORECASE)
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

    dangling_preps = r"(?:در|به|از|تا|با|برای|از\s+طریق|از\s+سوی|از\s+بابت|مربوط\s+به|واقع\s+در|قابل\s+دسترس\s+در)"
    for _ in range(2):
        text = re.sub(
            rf"(?:\s+{dangling_preps})+(?=\s*(?:$|[\.،؛:!?؟\]\)]|\s+(?:و|یا|اما|ولی|که|را)\b))",
            "",
            text,
        )

    text = re.sub(r"\s+([،؛:.!؟])", r"\1", text)
    text = re.sub(r"([،؛:])\s*([،؛:])", r"\1", text)
    text = re.sub(r"\s{2,}", " ", text).strip()
    return text


def clean_text_content(raw: str, max_len: int = DEFAULT_SUMMARY_LEN, strip_links_and_tags_text: bool = True) -> str:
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
    text = re.sub(r"@[A-Za-z0-9_]{2,}", " ", text)
    text = re.sub(
        r"(ادامه مطلب|بیشتر بخوانید|منبع\s*:.*|انتهای پیام.*|عضویت در کانال.*|لینک کانال.*|جوین در.*|ما را دنبال کنید.*)",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = strip_channel_promos(text)
    if strip_links_and_tags_text:
        text = strip_inline_links_and_hashtags(text)
    text = clean_dangling_phrases(text)
    text = re.sub(r"\s+", " ", text).strip()
    return smart_truncate(text, max_len)


def is_blocked_url(url: str) -> bool:
    if not url:
        return True
    try:
        host = urlparse(url).netloc.lower().replace("www.", "")
        if not host:
            return True
        return any(host == dom or host.endswith(f".{dom}") for dom in BLOCKED_LINK_DOMAINS)
    except Exception:
        return True


def matches_section(section: str, title: str, summary: str, full_text: str) -> tuple[bool, str]:
    combined = f"{title} {summary} {full_text}"
    if is_ad_or_promo(title, summary, full_text):
        return False, "news"

    norm = normalize_persian(_persian_digits_to_latin(combined))
    if not norm:
        return False, "news"

    item_type = "alert" if _count_matches(norm, HIGH_SIGNAL_IMPORTANT_KEYWORDS) >= 1 else (
        "update" if _count_matches(norm, IMPORTANT_KEYWORDS) >= 1 else "news"
    )

    if section == "cars":
        hits = _count_matches(norm, CARS_CORE_KEYWORDS)
        return (hits >= 1), item_type

    if section == "exams":
        if any(_has_phrase(norm, ex) for ex in EXAMS_EXCLUDE_KEYWORDS):
            return False, item_type
        act_hits = _count_matches(norm, EXAMS_ACTION_OR_EXAM_KEYWORDS)
        subj_hits = _count_matches(norm, EXAMS_SUBJECT_KEYWORDS)
        return (act_hits >= 1 and subj_hits >= 1), item_type

    if section == "notices":
        core_hits = _count_matches(norm, NOTICES_CORE_KEYWORDS)
        strong_hits = _count_matches(norm, NOTICES_STRONG_KEYWORDS)
        return (core_hits >= 1 and (strong_hits >= 1 or core_hits >= 2)), item_type

    if section == "cafenet":
        core_hits = _count_matches(norm, CAFENET_CORE_KEYWORDS)
        strong_hits = _count_matches(norm, CAFENET_STRONG_KEYWORDS)
        return (core_hits >= 1 or strong_hits >= 1), item_type

    return True, item_type


def _http_get_text(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "fa,en-US;q=0.9,en;q=0.8",
            "Connection": "close",
        },
    )
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
        raw_bytes = resp.read(MAX_DOWNLOAD_BYTES + 1)
        if len(raw_bytes) > MAX_DOWNLOAD_BYTES:
            raw_bytes = raw_bytes[:MAX_DOWNLOAD_BYTES]
        encoding = resp.headers.get_content_charset() or "utf-8"
        try:
            return raw_bytes.decode(encoding, errors="replace")
        except LookupError:
            return raw_bytes.decode("utf-8", errors="replace")


def fetch_telegram_source(source: dict, today_jalali: str, now_stamp: int) -> list[dict]:
    items: list[dict] = []
    html_doc = _http_get_text(source["url"])
    msg_blocks = re.findall(
        r'<div class="tgme_widget_message_wrap[^"]*"[^>]*>(.*?)</div>\s*</div>\s*</div>',
        html_doc,
        flags=re.DOTALL,
    )
    if not msg_blocks:
        msg_blocks = re.findall(
            r'<div class="tgme_widget_message[^"]*"[^>]*>(.*?)</div>\s*</div>',
            html_doc,
            flags=re.DOTALL,
        )

    for block in msg_blocks[-35:]:
        text_m = re.search(
            r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
            block,
            flags=re.DOTALL,
        )
        if not text_m:
            continue
        raw_html = text_m.group(1)

        dt_m = re.search(r'<time[^>]*datetime="([^"]+)"', block)
        dt_iso = dt_m.group(1) if dt_m else ""
        item_date, item_ts = parse_iso_datetime_str(dt_iso, today_jalali, now_stamp)

        full_clean = clean_text_content(raw_html, max_len=DEFAULT_FULL_LEN, strip_links_and_tags_text=True)
        if not full_clean or len(full_clean) < 12:
            continue
        if not is_fresh_news(item_date, full_clean, today_jalali, now_stamp):
            continue

        first_line = re.split(r"[\n\.!؟:]+", full_clean)[0].strip()
        title = smart_truncate(first_line if len(first_line) >= 8 else full_clean, 110)
        summary = smart_truncate(full_clean, DEFAULT_SUMMARY_LEN)

        items.append({
            "raw_title": title,
            "raw_summary": summary,
            "raw_full_text": full_clean,
            "date": item_date,
            "ts": item_ts,
        })
    return items


def fetch_rss_source(source: dict, today_jalali: str, now_stamp: int) -> list[dict]:
    items: list[dict] = []
    xml_text = _http_get_text(source["url"])
    parsed = feedparser.parse(xml_text)

    for entry in (parsed.entries or [])[:30]:
        item_date, item_ts = parse_feed_entry_date(entry, today_jalali, now_stamp)
        raw_title = str(entry.get("title") or "")
        raw_desc = str(entry.get("summary") or entry.get("description") or "")
        content_parts = [
            str(c.get("value") or "")
            for c in (entry.get("content") or [])
            if isinstance(c, dict)
        ]
        raw_body = " ".join([raw_desc] + content_parts).strip()

        title_clean = clean_text_content(raw_title, max_len=120, strip_links_and_tags_text=True)
        full_clean = clean_text_content(raw_body or raw_title, max_len=DEFAULT_FULL_LEN, strip_links_and_tags_text=True)
        if not title_clean and not full_clean:
            continue
        if not title_clean:
            title_clean = smart_truncate(full_clean, 110)
        if not full_clean:
            full_clean = title_clean

        if not is_fresh_news(item_date, full_clean, today_jalali, now_stamp):
            continue

        summary_clean = smart_truncate(full_clean, DEFAULT_SUMMARY_LEN)
        items.append({
            "raw_title": title_clean,
            "raw_summary": summary_clean,
            "raw_full_text": full_clean,
            "date": item_date,
            "ts": item_ts,
        })
    return items


def build_section_item(raw_item: dict, section: str, today_jalali: str, now_stamp: int, item_type: str) -> dict:
    title = raw_item["raw_title"]
    summary = raw_item["raw_summary"]
    full_text = raw_item["raw_full_text"]
    date_str = raw_item["date"]
    ts_val = raw_item["ts"]

    combined_text = f"{title} {full_text}"
    deadline_str = extract_deadline_info(combined_text)
    expired = is_deadline_expired(deadline_str, today_jalali, now_stamp)
    today_flag = is_today_item(date_str, today_jalali)
    reqs = extract_requirements_list(combined_text)

    reg_url = detect_portal_url(combined_text, section)
    if reg_url and is_blocked_url(reg_url):
        reg_url = ""
    portal_name = get_portal_display_name(reg_url) if reg_url else ""

    badge = detect_badge_label(title, summary, item_type, expired=expired)
    score = compute_priority_score(item_type, deadline_str, reg_url, reqs, today_flag, expired)

    uid_src = f"{section}|{date_str}|{normalize_persian(title)}|{normalize_persian(summary[:120])}"
    item_id = hashlib.sha1(uid_src.encode("utf-8")).hexdigest()[:12]

    customer_text = build_customer_copy_text(
        title=title,
        message=summary,
        deadline_str=deadline_str,
        reqs=reqs,
        reg_url=reg_url,
        portal_name=portal_name,
        date_str=date_str,
    )

    return {
        "id": item_id,
        "section": section,
        "type": item_type,
        "badge": badge,
        "title": title,
        "summary": summary,
        "full_text": full_text,
        "date": date_str,
        "ts": ts_val,
        "is_today": today_flag,
        "deadline": deadline_str,
        "is_expired": expired,
        "requirements": reqs,
        "portal_url": reg_url,
        "portal_name": portal_name,
        "score": score,
        "copy_text": customer_text,
    }


def collect_section(sec_key: str, sec_cfg: dict, today_jalali: str, now_stamp: int) -> list[dict]:
    sources = sec_cfg.get("sources") or []
    if not sources:
        return []

    t0 = time.monotonic()
    log(f"[START] شروع بخش '{sec_key}' با {len(sources)} منبع...")
    gathered: list[dict] = []

    pool = ThreadPoolExecutor(max_workers=min(8, max(1, len(sources))))
    future_map = {}
    for src in sources:
        fn = fetch_telegram_source if src["type"] == "telegram" else fetch_rss_source
        fut = pool.submit(fn, src, today_jalali, now_stamp)
        future_map[fut] = src["name"]

    done_futs = set()
    try:
        for fut in as_completed(future_map, timeout=SECTION_MAX_SECONDS):
            done_futs.add(fut)
            src_name = future_map[fut]
            try:
                res = fut.result(timeout=0.5)
                gathered.extend(res)
                log(f"[DONE] منبع '{src_name}': {len(res)} مورد خام")
            except FuturesTimeoutError:
                log(f"[WARN] تایم‌اوت در منبع '{src_name}'")
            except Exception as exc:
                log(f"[WARN] خطا در دریافت منبع '{src_name}': {exc}")
    except FuturesTimeoutError:
        pending = [name for f, name in future_map.items() if f not in done_futs]
        log(f"[WARN] عبور از منابع کند بخش '{sec_key}' پس از {SECTION_MAX_SECONDS}s: {pending}")

    pool.shutdown(wait=False)

    seen_hashes: set[str] = set()
    final_items: list[dict] = []

    for raw_it in gathered:
        ok, item_type = matches_section(
            sec_key,
            raw_it["raw_title"],
            raw_it["raw_summary"],
            raw_it["raw_full_text"],
        )
        if not ok:
            continue

        built = build_section_item(raw_it, sec_key, today_jalali, now_stamp, item_type)
        dedup_key = hashlib.md5(
            f"{normalize_persian(built['title'])}|{normalize_persian(built['summary'][:100])}".encode("utf-8")
        ).hexdigest()
        if dedup_key in seen_hashes:
            continue
        seen_hashes.add(dedup_key)
        final_items.append(built)

    final_items.sort(
        key=lambda x: (
            0 if not x.get("is_expired") else 1,
            -int(x.get("ts") or 0),
            -int(x.get("score") or 0),
        )
    )
    log(f"[INFO] بخش '{sec_key}': {len(final_items[:MAX_ITEMS_PER_SECTION])} خبر در {time.monotonic() - t0:.1f}s")
    return final_items[:MAX_ITEMS_PER_SECTION]


def build_important_items(all_sections: dict[str, list[dict]]) -> list[dict]:
    candidates: list[dict] = []
    seen_ids: set[str] = set()

    for sec_key in ("cafenet", "cars", "exams", "notices"):
        for it in all_sections.get(sec_key, []):
            if it.get("is_expired") or it["id"] in seen_ids:
                continue
            norm = normalize_persian(f"{it.get('title', '')} {it.get('summary', '')}")
            if (
                it.get("type") in ("alert", "update")
                or _count_matches(norm, HIGH_SIGNAL_IMPORTANT_KEYWORDS) >= 1
                or int(it.get("score") or 0) >= 65
            ):
                seen_ids.add(it["id"])
                clone = dict(it)
                clone["origin_section"] = sec_key
                candidates.append(clone)

    candidates.sort(
        key=lambda x: (
            -int(x.get("score") or 0),
            -int(x.get("ts") or 0),
        )
    )
    return candidates[:MAX_ITEMS_PER_SECTION]


def main() -> None:
    start_all = time.monotonic()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    now_ir = get_iran_now()
    now_stamp = int(now_ir.timestamp())
    today_jalali = get_today_jalali_str(now_ir)
    log(f"[INIT] شروع به‌روزرسانی اخبار برای تاریخ {today_jalali}")

    section_items: dict[str, list[dict]] = {}
    for sec_key in ("cafenet", "cars", "exams", "notices"):
        section_items[sec_key] = collect_section(sec_key, SECTIONS[sec_key], today_jalali, now_stamp)

    section_items["important"] = build_important_items(section_items)

    for sec_key, sec_cfg in SECTIONS.items():
        items_for_sec = section_items[sec_key][:MAX_ITEMS_PER_SECTION]
        pages = [
            items_for_sec[i : i + PAGE_SIZE]
            for i in range(0, len(items_for_sec), PAGE_SIZE)
        ] or [[]]
        payload = {
            "section": sec_key,
            "updated_at": today_jalali,
            "page_size": PAGE_SIZE,
            "total_items": len(items_for_sec),
            "total_pages": len(pages),
            "items": items_for_sec,
            "pages": pages,
        }
        sec_cfg["file"].write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    write_manifest(today_jalali, section_items)
    log(f"[OK] به‌روزرسانی اخبار در تاریخ {today_jalali} ظرف {time.monotonic() - start_all:.1f}s انجام شد.")


if __name__ == "__main__":
    main()
