import hashlib
import html as html_lib
import json
import math
import re
import socket
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
import urllib.request

IRAN_TZ = timezone(timedelta(hours=3, minutes=30))
DATA_DIR = Path("data")
PAGE_SIZE = 5
MAX_PAGES = 8
MAX_ITEMS_PER_SECTION = PAGE_SIZE * MAX_PAGES
DEFAULT_SUMMARY_LEN = 750
DEFAULT_FULL_LEN = 1200

HTTP_TIMEOUT = 3
MAX_STALE_DAYS = 45
MAX_DOWNLOAD_BYTES = 800 * 1024
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

SECTIONS = {
    "important": {"file": DATA_DIR / "important.json", "sources": []},
    "cafenet": {
        "file": DATA_DIR / "cafenet.json",
        "sources": [
            {"name": "CoffeenetManager", "url": "https://t.me/s/CoffeenetManager"},
            {"name": "akhbar_cafenet", "url": "https://t.me/s/akhbar_cafenet"},
            {"name": "nerkh_net", "url": "https://t.me/s/nerkh_net"},
            {"name": "ertebat_ba_adminhaa2", "url": "https://t.me/s/ertebat_ba_adminhaa2"},
        ],
    },
    "cars": {
        "file": DATA_DIR / "cars.json",
        "sources": [
            {"name": "sabtnamkh0dro", "url": "https://t.me/s/sabtnamkh0dro"},
        ],
    },
    "exams": {
        "file": DATA_DIR / "exams.json",
        "sources": [
            {"name": "madaras_da", "url": "https://t.me/s/madaras_da"},
            {"name": "eestekhdam_com", "url": "https://t.me/s/eestekhdam_com"},
        ],
    },
    "notices": {
        "file": DATA_DIR / "notices.json",
        "sources": [
            {"name": "taxpress", "url": "https://t.me/s/taxpress"},
        ],
    },
}

CAFENET_KEYWORDS = [
    "کافی نت", "کافی‌نت", "نرخ خدمات", "نرخ نامه", "نرخ‌نامه", "تعرفه",
    "ثبت نام", "ثبتنام", "تمدید", "مهلت", "اطلاعیه", "بخشنامه", "سامانه",
    "یارانه", "کالابرگ", "دهک", "وام", "تسهیلات", "سهام عدالت", "مالیات",
    "اظهارنامه", "مودیان", "سجام", "گذرنامه", "گواهینامه", "نظام وظیفه",
    "کارت سوخت", "تعویض پلاک", "پلیس +10", "ثبت احوال", "ثنا", "مسکن",
]

CARS_KEYWORDS = [
    "خودرو", "ماشین", "ایران خودرو", "ایران‌خودرو", "سایپا", "پارس خودرو",
    "بهمن موتور", "مدیران خودرو", "کرمان موتور", "فروش فوری", "پیش فروش",
    "فروش فوق العاده", "یکپارچه", "قرعه کشی", "ثبت نام خودرو", "وکالتی",
    "کارت سوخت", "تعویض پلاک", "فرسوده", "اسقاط", "وارداتی",
]

EXAMS_KEYWORDS = [
    "کنکور", "سنجش", "آزمون", "استخدام", "استخدامی", "دانشگاه", "فرهنگیان",
    "آموزش و پرورش", "مدارس", "مدرسه", "مای مدیو", "نتایج", "انتخاب رشته",
    "کارت ورود به جلسه", "ثبت نام", "فراخوان", "امتحان", "نهایی",
]

NOTICES_KEYWORDS = [
    "مالیات", "مالیاتی", "اظهارنامه", "مودیان", "سامانه مودیان", "تبصره 100",
    "یارانه", "کالابرگ", "دهک", "سهام عدالت", "ابلاغیه", "ثنا", "بخشنامه",
    "بازنشسته", "تامین اجتماعی", "بیمه", "اطلاعیه", "فراخوان", "ثبت نام",
]

EXCLUDE_WORDS = [
    "تبلیغ", "تبلیغات", "رپورتاژ", "آگهی ویژه", "کد تخفیف", "پروکسی",
    "فیلترشکن", "کسب درآمد", "پورسانت", "هشدار هواشناسی", "هواشناسی",
    "همکاران محترم", "ربات های ویژه", "ربات‌های ویژه", "گروه تلگرامی",
    "کانال تلگرامی", "لینک گروه", "لینک کانال", "عضویت در گروه",
    "عضویت در کانال", "پاداش معرفی", "تخفیف خیلی ویژه",
]

EMOJI_PATTERN = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0000FE00-\U0000FE0F"
    "\U0001F1E6-\U0001F1FF"
    "]+",
    flags=re.UNICODE,
)


def log(msg: str) -> None:
    print(msg, flush=True)


def get_iran_now() -> datetime:
    return datetime.now(timezone.utc).astimezone(IRAN_TZ)


def gregorian_to_jalali(gy: int, gm: int, gd: int) -> tuple[int, int, int]:
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    if gy > 1600:
        jy, gy = 979, gy - 1600
    else:
        jy, gy = 0, gy - 621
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
        gy, jy = 1600, jy - 979
    else:
        gy, jy = 621, jy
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
    leap = 29 if (gy % 4 == 0 and (gy % 100 != 0 or gy % 400 == 0)) else 28
    for gm, m_len in enumerate([31, leap, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], start=1):
        if gd <= m_len:
            return gy, gm, gd
        gd -= m_len
    return gy, 12, gd


def get_today_jalali_str(now_ir: datetime) -> str:
    jy, jm, jd = gregorian_to_jalali(now_ir.year, now_ir.month, now_ir.day)
    return f"{jy:04d}/{jm:02d}/{jd:02d}"


def jalali_str_to_ts(j_str: str, fallback_ts: int) -> int:
    m = re.match(r"^(\d{4})/(\d{2})/(\d{2})$", j_str or "")
    if not m:
        return fallback_ts
    try:
        gy, gm, gd = jalali_to_gregorian(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return int(datetime(gy, gm, gd, 12, 0, 0, tzinfo=IRAN_TZ).timestamp())
    except Exception:
        return fallback_ts


def parse_iso_to_jalali_ts(dt_str: str, fallback_jalali: str, fallback_ts: int) -> tuple[str, int]:
    if not dt_str:
        return fallback_jalali, fallback_ts
    try:
        dt_obj = datetime.fromisoformat(dt_str.strip().replace("Z", "+00:00"))
        if dt_obj.tzinfo is None:
            dt_obj = dt_obj.replace(tzinfo=timezone.utc)
        ir_dt = dt_obj.astimezone(IRAN_TZ)
        jy, jm, jd = gregorian_to_jalali(ir_dt.year, ir_dt.month, ir_dt.day)
        return f"{jy:04d}/{jm:02d}/{jd:02d}", int(ir_dt.timestamp())
    except Exception:
        return fallback_jalali, fallback_ts


def norm_fa(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\u200c", " ").replace("ي", "ی").replace("ك", "ک")
    text = re.sub(r"[^\w\s\u0600-\u06FF]", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def clean_html_text(raw: str, max_len: int) -> str:
    if not raw:
        return ""
    txt = html_lib.unescape(raw)
    txt = re.sub(r"<br\s*/?>", " ", txt, flags=re.IGNORECASE)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = EMOJI_PATTERN.sub(" ", txt)
    txt = re.sub(r"https?://\S+|\bt\.me/\S+|@\w+|#\S+", " ", txt)
    txt = re.sub(
        r"(?:لینک\s+سامانه|آدرس\s+سامانه|آدرس\s+سایت\s*:?|لطفا\s+به\s+اشتراک\s+بگذارید|لطفاً\s+به\s+اشتراک\s+بگذارید)",
        " ",
        txt,
        flags=re.IGNORECASE,
    )
    txt = re.sub(r"\s+", " ", txt).strip(" .،؛:")
    if len(txt) > max_len:
        cut = txt[:max_len]
        if " " in cut:
            cut = cut.rsplit(" ", 1)[0]
        txt = cut.strip(" .،؛:") + "..."
    return txt


def fetch_telegram_page(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Connection": "close"})
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
        data = resp.read(MAX_DOWNLOAD_BYTES)
        return data.decode("utf-8", errors="replace")


def parse_telegram_html(html_doc: str, today_jalali: str, now_stamp: int) -> list[dict]:
    blocks = re.findall(
        r'<div class="tgme_widget_message_wrap[^"]*"[^>]*>(.*?)</div>\s*</div>\s*</div>',
        html_doc,
        flags=re.DOTALL,
    )
    if not blocks:
        blocks = re.findall(r'<div class="tgme_widget_message_text[^"]*"[^>]*>.*?</div>', html_doc, flags=re.DOTALL)

    out: list[dict] = []
    for blk in blocks[-20:]:
        tm = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', blk, flags=re.DOTALL)
        if not tm:
            continue
        full_txt = clean_html_text(tm.group(1), DEFAULT_FULL_LEN)
        if len(full_txt) < 12:
            continue
        dt_m = re.search(r'<time[^>]*datetime="([^"]+)"', blk)
        j_date, ts_val = parse_iso_to_jalali_ts(dt_m.group(1) if dt_m else "", today_jalali, now_stamp)
        if (now_stamp - jalali_str_to_ts(j_date, now_stamp)) / 86400.0 > MAX_STALE_DAYS:
            continue
        first_line = re.split(r"[\n\.!؟:]+", full_txt)[0].strip()
        title = (first_line[:110] if len(first_line) >= 8 else full_txt[:110]).strip(" .،؛:")
        summary = clean_html_text(tm.group(1), DEFAULT_SUMMARY_LEN)
        out.append({"title": title, "summary": summary, "full_text": full_txt, "date": j_date, "ts": ts_val})
    return out


def match_keywords(section: str, text: str) -> bool:
    n = norm_fa(text)
    if not n or any(norm_fa(w) in n for w in EXCLUDE_WORDS):
        return False
    kws = {
        "cafenet": CAFENET_KEYWORDS,
        "cars": CARS_KEYWORDS,
        "exams": EXAMS_KEYWORDS,
        "notices": NOTICES_KEYWORDS,
    }.get(section, [])
    return any(norm_fa(k) in n for k in kws)


def load_old_items(path: Path, today_jalali: str, now_stamp: int) -> list[dict]:
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        valid = []
        for it in raw.get("items") or []:
            j_date = it.get("date") or today_jalali
            if (now_stamp - jalali_str_to_ts(j_date, now_stamp)) / 86400.0 <= MAX_STALE_DAYS:
                cleaned_it = dict(it)
                cleaned_it["title"] = clean_html_text(cleaned_it.get("title", ""), 110)
                cleaned_it["summary"] = clean_html_text(cleaned_it.get("summary", ""), DEFAULT_SUMMARY_LEN)
                cleaned_it["full_text"] = clean_html_text(cleaned_it.get("full_text", ""), DEFAULT_FULL_LEN)
                cleaned_it["copy_text"] = f"📢 {cleaned_it['title']}\n📅 تاریخ: {cleaned_it.get('date', today_jalali)}\n\n{cleaned_it['summary']}"
                valid.append(cleaned_it)
        return valid
    except Exception:
        return []


def build_item(raw: dict, section: str, today_jalali: str) -> dict:
    uid = hashlib.sha1(f"{section}|{raw['date']}|{norm_fa(raw['title'])}".encode("utf-8")).hexdigest()[:12]
    return {
        "id": uid,
        "section": section,
        "type": "news",
        "badge": "اطلاعیه",
        "title": raw["title"],
        "summary": raw["summary"],
        "full_text": raw["full_text"],
        "date": raw["date"],
        "ts": raw["ts"],
        "is_today": raw["date"] == today_jalali,
        "deadline": "",
        "is_expired": False,
        "requirements": [],
        "portal_url": "",
        "portal_name": "",
        "score": 50,
        "copy_text": f"📢 {raw['title']}\n📅 تاریخ: {raw['date']}\n\n{raw['summary']}",
    }


def collect_section(sec_key: str, cfg: dict, today_jalali: str, now_stamp: int) -> list[dict]:
    sources = cfg.get("sources") or []
    if not sources:
        return []
    t0 = time.monotonic()
    log(f"[SECTION {sec_key}] شروع ({len(sources)} کانال)")
    collected: list[dict] = []

    for src in sources:
        s_t0 = time.monotonic()
        log(f"  -> {src['name']} ...")
        try:
            html_doc = fetch_telegram_page(src["url"])
            parsed = parse_telegram_html(html_doc, today_jalali, now_stamp)
            log(f"  <- {src['name']}: {len(parsed)} پیام خام ({time.monotonic() - s_t0:.1f}s)")
            for p in parsed:
                if match_keywords(sec_key, f"{p['title']} {p['full_text']}"):
                    collected.append(build_item(p, sec_key, today_jalali))
        except Exception as e:
            log(f"  !! رد شد {src['name']} ({time.monotonic() - s_t0:.1f}s): {e}")

    seen = set()
    final: list[dict] = []
    for it in collected:
        if it["id"] not in seen:
            seen.add(it["id"])
            final.append(it)

    if len(final) < MAX_ITEMS_PER_SECTION:
        for old in load_old_items(cfg["file"], today_jalali, now_stamp):
            if match_keywords(sec_key, f"{old.get('title', '')} {old.get('full_text', '')}"):
                oid = old.get("id") or hashlib.sha1(norm_fa(old.get("title", "")).encode("utf-8")).hexdigest()[:12]
                if oid not in seen:
                    seen.add(oid)
                    final.append(old)
                    if len(final) >= MAX_ITEMS_PER_SECTION:
                        break

    final.sort(key=lambda x: -int(x.get("ts") or 0))
    log(f"[SECTION {sec_key}] پایان: {len(final[:MAX_ITEMS_PER_SECTION])} خبر در {time.monotonic() - t0:.1f}s")
    return final[:MAX_ITEMS_PER_SECTION]


def main() -> None:
    t_start = time.monotonic()
    socket.setdefaulttimeout(HTTP_TIMEOUT)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    now_ir = get_iran_now()
    now_stamp = int(now_ir.timestamp())
    today_jalali = get_today_jalali_str(now_ir)
    log(f"[START] تاریخ {today_jalali}")

    sec_map: dict[str, list[dict]] = {}
    for key in ("cafenet", "cars", "exams", "notices"):
        sec_map[key] = collect_section(key, SECTIONS[key], today_jalali, now_stamp)

    sec_map["important"] = [
        it for k in ("cafenet", "cars", "exams", "notices") for it in sec_map[k]
    ][:MAX_ITEMS_PER_SECTION]

    manifest_sections = {}
    for key, cfg in SECTIONS.items():
        items = sec_map[key][:MAX_ITEMS_PER_SECTION]
        pages = [items[i : i + PAGE_SIZE] for i in range(0, len(items), PAGE_SIZE)] or [[]]
        cfg["file"].write_text(
            json.dumps(
                {
                    "section": key,
                    "updated_at": today_jalali,
                    "page_size": PAGE_SIZE,
                    "total_items": len(items),
                    "total_pages": len(pages),
                    "items": items,
                    "pages": pages,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        manifest_sections[key] = {
            "file": f"{key}.json",
            "total_items": len(items),
            "total_pages": len(pages),
            "today_items": sum(1 for x in items if x.get("is_today")),
            "active_items": len(items),
        }

    (DATA_DIR / "manifest.json").write_text(
        json.dumps(
            {
                "version": 51,
                "updated_at": today_jalali,
                "page_size": PAGE_SIZE,
                "max_pages": MAX_PAGES,
                "sections": manifest_sections,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    log(f"[DONE] کل فرآیند در {time.monotonic() - t_start:.1f}s تمام شد.")


if __name__ == "__main__":
    main()
