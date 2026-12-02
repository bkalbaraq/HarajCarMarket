"""
normalize.py
------------
Turns raw Haraj listing text (Arabic + English) into structured fields and runs
a rule-based condition/flaw scan across multiple categories: cars, graphics
cards (GPUs), electronics, and general marketplace items. Works fully offline.
"""

import datetime
import re
import unicodedata

from categories import CAR_POSITIVES, CAR_RED_FLAGS, get_category

# --------------------------------------------------------------------------- #
# Arabic text helpers
# --------------------------------------------------------------------------- #

_ARABIC_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_TATWEEL = "\u0640"

# Eastern-Arabic & Persian digits -> ASCII
_DIGIT_MAP = {
    **{ord(a): ord(b) for a, b in zip("٠١٢٣٤٥٦٧٨٩", "0123456789")},
    **{ord(a): ord(b) for a, b in zip("۰۱۲۳۴۵۶۷۸۹", "0123456789")},
}


def normalize_text(text: str) -> str:
    """Lowercase, strip diacritics/tatweel, unify alef/yaa/taa-marbuta, map digits.

    This makes keyword matching robust to the many spellings used on Haraj
    (e.g. تشليح with diacritics, نظيفه / نظيفة, آيفون / ايفون, etc.).
    """
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", str(text))
    text = text.translate(_DIGIT_MAP)
    text = _ARABIC_DIACRITICS.sub("", text)
    text = text.replace(_TATWEEL, "")
    # Unify common Arabic letter variants
    text = (
        text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
        .replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    )
    return text.lower().strip()


# --------------------------------------------------------------------------- #
# Car make / model dictionary (Arabic + English aliases -> canonical English)
# --------------------------------------------------------------------------- #

MAKES = {
    "Toyota": ["تويوتا", "toyota"],
    "Lexus": ["لكزس", "لكسز", "lexus"],
    "Nissan": ["نيسان", "نسان", "nissan"],
    "Hyundai": ["هيونداي", "هونداي", "hyundai"],
    "Kia": ["كيا", "kia"],
    "Honda": ["هوندا", "honda"],
    "Ford": ["فورد", "ford"],
    "Chevrolet": ["شفروليه", "شفرولية", "شيفروليه", "chevrolet", "chevy"],
    "GMC": ["جمس", "جي ام سي", "gmc"],
    "Mercedes": ["مرسيدس", "مرسديس", "mercedes", "benz"],
    "BMW": ["بي ام دبليو", "bmw"],
    "Mazda": ["مازدا", "mazda"],
    "Mitsubishi": ["ميتسوبيشي", "متسوبيشي", "mitsubishi"],
    "Dodge": ["دودج", "dodge"],
    "Genesis": ["جينيسيس", "genesis"],
    "Cadillac": ["كاديلاك", "cadillac"],
    "Land Rover": ["لاند روفر", "land rover", "range rover", "رنج روفر"],
}

MODELS = {
    "Land Cruiser": ("Toyota", ["لاند كروزر", "لاندكروزر", "land cruiser", "lc"]),
    "Camry": ("Toyota", ["كامري", "camry"]),
    "Corolla": ("Toyota", ["كورولا", "corolla"]),
    "Hilux": ("Toyota", ["هايلوكس", "هايلكس", "hilux"]),
    "Accord": ("Honda", ["اكورد", "accord"]),
    "Civic": ("Honda", ["سيفيك", "civic"]),
    "Sonata": ("Hyundai", ["سوناتا", "sonata"]),
    "Elantra": ("Hyundai", ["النترا", "elantra"]),
    "Sunny": ("Nissan", ["صني", "sunny"]),
    "Patrol": ("Nissan", ["باترول", "patrol"]),
    "Altima": ("Nissan", ["التيما", "altima"]),
    "Tahoe": ("Chevrolet", ["تاهو", "tahoe"]),
    "Suburban": ("Chevrolet", ["سوبربان", "suburban"]),
    "Yukon": ("GMC", ["يوكن", "yukon"]),
    "Pajero": ("Mitsubishi", ["باجيرو", "pajero"]),
    "Lancer": ("Mitsubishi", ["لانسر", "lancer"]),
}


def _word(t: str, w: str) -> bool:
    """Whole-word match (avoids 'صني'/'kia' matching inside another word)."""
    return re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", t) is not None


def detect_make_model(text: str):
    """Return (make, model) best-guess from normalized text; either may be None."""
    t = normalize_text(text)
    model_found = None
    make_found = None
    for model, (make, aliases) in MODELS.items():
        if any(_word(t, normalize_text(a)) for a in aliases):
            model_found, make_found = model, make
            break
    if make_found is None:
        for make, aliases in MAKES.items():
            if any(_word(t, normalize_text(a)) for a in aliases):
                make_found = make
                break
    return make_found, model_found


# --------------------------------------------------------------------------- #
# Spelling variants (cars + popular tech items)
# --------------------------------------------------------------------------- #

CAR_NAME_VARIANTS = [
    # Suzuki
    ["جيمني", "جمني", "jimny"],
    ["سويفت", "سوفت", "swift"],
    ["فيتارا", "فتارا", "vitara"],
    # Mitsubishi
    ["باجيرو", "باجيروا", "بجيرو", "باجيور", "باحيرو", "ياجيرو", "pajero"],
    ["لانسر", "لانسير", "lancer"],
    # Toyota
    ["لاند كروزر", "لاندكروزر", "لاندكروز", "land cruiser"],
    ["هايلكس", "هايلوكس", "هيلوكس", "هايلكز", "hilux"],
    ["كامري", "كامرى", "camry"],
    ["كورولا", "كرولا", "كورلا", "كوريلا", "كرلا", "corolla"],
    ["يارس", "ياريس", "yaris"],
    ["برادو", "prado"],
    ["فورتشنر", "فورتونر", "fortuner"],
    ["افالون", "أفالون", "avalon"],
    ["راف فور", "راف4", "rav4"],
    # Hyundai / Kia
    ["اكسنت", "أكسنت", "اكسينت", "accent"],
    ["النترا", "إلنترا", "الينترا", "elantra"],
    ["سوناتا", "سوناته", "sonata"],
    ["توسان", "توكسون", "tucson"],
    ["سنتافي", "سانتافي", "سانتا في", "santa fe"],
    ["ازيرا", "أزيرا", "azera"],
    ["سيراتو", "سراتو", "cerato"],
    ["سبورتاج", "سبورتيج", "sportage"],
    ["سورنتو", "سورينتو", "sorento"],
    ["اوبتيما", "أوبتيما", "optima"],
    # Nissan
    ["صني", "sunny"],
    ["باترول", "patrol"],
    ["التيما", "ألتيما", "altima"],
    ["ماكسيما", "مكسيما", "maxima"],
    ["اكستريل", "اكس تريل", "x-trail"],
    ["نافارا", "نفارا", "navara"],
    # Honda
    ["اكورد", "أكورد", "accord"],
    ["سيفيك", "سيفك", "civic"],
    # GM / Ford / Chrysler
    ["تاهو", "tahoe"],
    ["يوكن", "يوكون", "yukon"],
    ["سوبربان", "سبربان", "suburban"],
    ["سلفرادو", "سيلفرادو", "silverado"],
    ["سييرا", "سيرا", "sierra"],
    ["كابرس", "كابريس", "caprice"],
    ["ماليبو", "malibu"],
    ["تورس", "توروس", "taurus"],
    ["اكسبلورر", "اكسبلور", "explorer"],
    ["اكسبديشن", "اكسبيدشن", "expedition"],
    ["تشارجر", "شارجر", "charger"],
    ["دورانجو", "durango"],
    ["جراند شيروكي", "قراند شيروكي", "grand cherokee"],
    ["رانجلر", "رانقلر", "wrangler"],
    ["رنج روفر", "رينج روفر", "range rover"],
    # Extra models (for other-car detection)
    ["باثفايندر", "باثفندر", "باثفيندر", "pathfinder"],
    ["سنترا", "sentra"], ["كيكس", "kicks"], ["مورانو", "murano"], ["ارمادا", "armada"],
    ["قاشقاي", "qashqai"], ["اورفان", "urvan"],
    ["هايلاندر", "highlander"], ["هايس", "hiace"], ["كوستر", "coaster"],
    ["انوفا", "إنوفا", "innova"], ["رايز", "raize"], ["راش", "rush"], ["شاص"],
    ["سيكويا", "sequoia"], ["تندرا", "tundra"], ["اف جي", "fj"],
    ["كرنفال", "كارنفال", "carnival"], ["ريو", "rio"], ["بيكانتو", "picanto"],
    ["موهافي", "mohave"], ["تيلورايد", "telluride"], ["سيلتوس", "seltos"],
    ["كريتا", "creta"], ["كونا", "kona"], ["فيلوستر", "veloster"], ["باليسيد", "palisade"],
    ["موستنج", "موستانج", "mustang"], ["كمارو", "كامارو", "camaro"],
    ["امبالا", "impala"], ["كابتيفا", "captiva"], ["ترافيرس", "traverse"],
    ["سبارك", "spark"], ["افيو", "aveo"], ["اوبترا", "optra"],
    ["فيوجن", "fusion"], ["ايدج", "edge"], ["رينجر", "ranger"], ["برونكو", "bronco"],
    ["شيروكي", "cherokee"], ["اكسبلورر سبورت"],
    ["امجراند", "emgrand"], ["كولراي", "coolray"], ["هافال", "haval"],
    ["جيتور", "jetour"], ["تيقو", "tiggo"],
]

MAKE_NAME_VARIANTS = [
    ["تويوتا", "تيوتا", "تايوتا", "toyota"],
    ["هيونداي", "هونداي", "هيونداى", "hyundai"],
    ["ميتسوبيشي", "متسوبيشي", "مستوبيشي", "مستبيشي", "mitsubishi"],
    ["نيسان", "نيسن", "nissan"],
    ["لكزس", "لكسز", "lexus"],
    ["شفروليه", "شيفروليه", "شفر", "chevrolet"],
    ["جمس", "gmc"],
    ["فورد", "ford"],
    ["كيا", "kia"],
    ["هوندا", "honda"],
    ["سوزوكي", "suzuki"],
    ["مازدا", "mazda"],
]

TECH_NAME_VARIANTS = [
    ["بلايستيشن 5", "بلاستيشن 5", "سوني 5", "ps5"],
    ["بلايستيشن 4", "بلاستيشن 4", "سوني 4", "ps4"],
    ["اكس بوكس", "اكسبوكس", "xbox"],
    ["نينتندو سويتش", "سويتش", "nintendo switch"],
    ["ستيم ديك", "steam deck"],
    ["ايفون 16 برو ماكس", "iphone 16 pro max"],
    ["ايفون 16 برو", "iphone 16 pro"],
    ["ايفون 15 برو ماكس", "iphone 15 pro max"],
    ["ايفون 15 برو", "iphone 15 pro"],
    ["ايفون 14 برو ماكس", "iphone 14 pro max"],
    ["ايفون 14 برو", "iphone 14 pro"],
    ["ماك بوك", "ماكبوك", "macbook"],
    ["ايباد برو", "ipad pro"],
    ["ايباد اير", "ipad air"],
    ["ساعة ابل", "ساعه ابل", "apple watch"],
    ["ايربودز", "airpods"],
    ["جالكسي", "جلاكسي", "سامسونج", "galaxy"],
]


def spelling_variants(name: str, category: str = "cars") -> list:
    """All spellings of `name` to search for, starting with `name` itself."""
    target = normalize_text(name)
    out, seen = [name], {target}
    if category == "cars":
        groups = CAR_NAME_VARIANTS + MAKE_NAME_VARIANTS
    else:
        groups = TECH_NAME_VARIANTS
    for group in groups:
        if target in {normalize_text(g) for g in group}:
            for g in group:
                n = normalize_text(g)
                if n not in seen:
                    seen.add(n)
                    out.append(g)
            break
    # For GPUs like "RTX 4070", also match compact form "RTX4070" in text checks
    # (note: we don't always want to run an extra Haraj search for bare "4070" because it's noisy,
    #  but "rtx4070" is harmless if user typed "rtx 4070").
    return out


# --------------------------------------------------------------------------- #
# Swap / WTB / Bundle / Financing detectors
# --------------------------------------------------------------------------- #

_SWAP_WORDS = [
    "البدل", "بدل", "للبدل", "مثل", "اقبل", "ابغي", "ابي", "مقابل",
    "نشتري", "اصلاح", "يركب", "تركب", "لسيارات", "يناسب", "مناسب",
    "ابدل", "مبادله",
]

# WTB (Wanted To Buy) openers at the start of a title.
# Care: "مطلوب 45 الف" is a PRICE, not a WTB! So "مطلوب" followed by a digit is NOT WTB.
_WTB_TITLE_RE = re.compile(
    r"^(?:مطلوب(?!\s*\d)|ابغي\s+اشتري|ابي\s+اشتري|ابحث\s+عن|محتاج\s+اشتري|للشراء|wtb\b)",
    re.IGNORECASE,
)


def detect_wtb(title: str, description: str = "") -> bool:
    """True if the post is a buyer asking to buy an item (Wanted To Buy / مطلوب)."""
    t_title = normalize_text(title)
    if _WTB_TITLE_RE.search(t_title):
        return True
    if t_title.startswith("مطلوب ") and not re.match(r"^مطلوب\s*\d", t_title):
        return True
    return False


_FINANCING_KEYWORDS = [
    "تقبيل", "للتقبيل", "مقابل التنازل", "للتنازل", "تنازل بنك",
    "متبقي اقساط", "اقساط متبقيه", "باقي اقساط", "دفعه اخيره",
    "الدفعه الاخيره", "ايجار منتهي بالتمليك", "منتهي بالتمليك",
]


def detect_financing(title: str, description: str = "") -> bool:
    """True if a car listing is a loan/lease takeover (تقبيل / أقساط) rather than a cash sale."""
    t = normalize_text(f"{title} {description}")
    return has_keyword(_tokens(t), _FINANCING_KEYWORDS)


def detect_condition_tier(title: str, description: str = "") -> str:
    """Classify item as 'new', 'refurbished', or 'used'.

    Careful not to confuse 'سعره جديد 3000' or 'اخو الجديد' / 'شبه جديد' with brand new!
    """
    t = normalize_text(f"{title} {description}")
    if re.search(r"(?<!\w)(?:مجدد|مجدده|refurbished)(?!\w)", t):
        return "refurbished"
    # Strip phrases that contain "جديد" without meaning the item itself is brand new
    t_clean = re.sub(
        r"(?:سعرها?\s*جديد|سعر\s*الجديد|اخو\s*الجديد|شبه\s*جديد|كالجديد|مثل\s*الجديد|جديد\s*في\s*جرير|جديد\s*بالوكاله|مجدد\s*الاستماره)",
        " ",
        t,
    )
    new_patterns = [
        r"(?<!\w)(?:مختم|مختوم|مقفل|بتغليف\s*المصنع|لم\s*يستخدم|غير\s*مستخدم|اصفار)(?!\w)",
        r"(?<!\w)(?:brand\s*new|sealed|unopened|bnib)(?!\w)",
        r"^(?:جديد|جديده)(?!\w)",
        r"(?:الحاله|حالته|حالتها)\s*[:\-]?\s*(?:جديد|جديده)",
        r"(?<!\w)(?:جديد|جديده)\s*(?:بالكرتون|بكرتونه|مختم|غير\s*مفتوح)",
    ]
    if any(re.search(p, t_clean) for p in new_patterns):
        return "new"
    return "used"


# --------------------------------------------------------------------------- #
# GPU extraction & PC/laptop bundle detection
# --------------------------------------------------------------------------- #

_GPU_RE = re.compile(
    r"(?<!\w)(?:(?:geforce|nvidia|amd|radeon|intel)\s+)?"
    r"(rtx|gtx|rx|arc)\s*[-]?\s*([ab]?\d{3,4})\s*"
    r"(ti\s*super|super\s*ti|xtx|xt|ti|super|gre|m|max-q)?(?!\w)",
    re.IGNORECASE,
)

# Bare NVIDIA/AMD model numbers when seller omits "RTX"/"RX" (e.g., "كرت شاشة 4070 super")
_BARE_GPU_RE = re.compile(
    r"(?<!\w)(5090|5080|5070|5060|4090|4080|4070|4060|4050|"
    r"3090|3080|3070|3060|3050|2080|2070|2060|1660|1650|1080|1070|1060|"
    r"9070|7900|7800|7700|7600|6950|6900|6800|6750|6700|6650|6600)"
    r"\s*(ti\s*super|super\s*ti|xtx|xt|ti|super|gre)?(?!\w)",
    re.IGNORECASE,
)

_GPU_BRANDS = {
    "ASUS": ["asus", "اسوس", "ايسوس", "rog", "strix", "tuf", "asus dual"],
    "MSI": ["msi", "ام اس اي", "ventus", "suprim", "gaming x", "gaming trio"],
    "Gigabyte": ["gigabyte", "قيقابايت", "جيجابايت", "aorus", "windforce", "eagle"],
    "Zotac": ["zotac", "زوتاك", "trinity", "twin edge"],
    "EVGA": ["evga", "ايفجا", "ftw3", "xc3"],
    "Gainward": ["gainward", "قينوارد", "panther", "phoenix", "phantom"],
    "Palit": ["palit", "باليت", "gamerock", "jetstream"],
    "PNY": ["pny", "verto", "xlr8"],
    "Galax": ["galax", "كالكس", "جالاكس", "kfa2"],
    "Inno3D": ["inno3d", "ichill"],
    "Sapphire": ["sapphire", "سافاير", "nitro+", "nitro", "pulse"],
    "XFX": ["xfx", "merc", "qick", "swft"],
    "PowerColor": ["powercolor", "red devil", "hellhound", "fighter"],
    "ASRock": ["asrock", "اسروك", "taichi", "phantom gaming", "steel legend"],
    "NVIDIA FE": ["founders edition", "فاوندرز"],
}

_AMD_SERIES = {"9070", "7900", "7800", "7700", "7600", "6950", "6900", "6800", "6750", "6700", "6650", "6600"}
_GTX_SERIES = {"1660", "1650", "1080", "1070", "1060"}


def _canonical_gpu_name(prefix: str, num: str, suffix: str | None) -> str:
    p = prefix.upper()
    n = num.upper()
    s = re.sub(r"\s+", " ", (suffix or "").strip().lower())
    if s in ("ti super", "super ti"):
        s_fmt = "Ti SUPER"
    elif s == "super":
        s_fmt = "SUPER"
    elif s == "ti":
        s_fmt = "Ti"
    elif s in ("xt", "xtx", "gre"):
        s_fmt = s.upper()
    else:
        s_fmt = ""
    return f"{p} {n}" + (f" {s_fmt}" if s_fmt else "")


def extract_gpu_model(title: str, description: str = "") -> str | None:
    """Return canonical GPU model like 'RTX 4070 Ti SUPER' or 'RX 7800 XT', preferring title."""
    for src in (title or "", description or ""):
        t = normalize_text(src)
        m = _GPU_RE.search(t)
        if m:
            return _canonical_gpu_name(m.group(1), m.group(2), m.group(3))
        m2 = _BARE_GPU_RE.search(t)
        if m2:
            num = m2.group(1)
            suf = m2.group(2)
            if num in _AMD_SERIES:
                pref = "RX"
            elif num in _GTX_SERIES:
                pref = "GTX"
            else:
                pref = "RTX"
            return _canonical_gpu_name(pref, num, suf)
    return None


def extract_gpu_specs(title: str, description: str = "") -> dict:
    """Extract GPU variant, VRAM, brand, cooling, and condition tier."""
    specs = {}
    gpu = extract_gpu_model(title, description)
    if gpu:
        specs["gpu_model"] = gpu

    t = normalize_text(f"{title} {description}")
    # VRAM (4GB to 48GB - ignore 32GB/64GB if right next to DDR/RAM)
    for m in re.finditer(r"\b(4|6|8|10|11|12|16|20|24|32|48)\s*(?:gb|g|قيقا|جيجا)\b", t):
        before = t[max(0, m.start() - 25):m.start()]
        after = t[m.end():m.end() + 18]
        if any(w in before or w in after for w in ("ram", "ddr", "رام", "ssd", "nvme", "تخزين")):
            continue
        specs["vram"] = f"{m.group(1)}GB"
        break

    # AIB Brand (prefer title first so a PSU/motherboard brand in description doesn't win)
    t_title = normalize_text(title)
    for src in (t_title, t):
        found_brand = None
        for brand, aliases in _GPU_BRANDS.items():
            if any(_word(src, normalize_text(a)) for a in aliases):
                found_brand = brand
                break
        if found_brand:
            specs["brand"] = found_brand
            break

    # Cooling
    if re.search(r"(?:3\s*(?:مراوح|fans?)|ثلاث\s*مراوح|triple\s*fan|3x)", t):
        specs["cooling"] = "3-Fan"
    elif re.search(r"(?:2\s*(?:مراوح|مروحتين|fans?)|مروحتين|dual\s*fan|2x)", t):
        specs["cooling"] = "2-Fan"
    elif re.search(r"(?:تبريد\s*مائي|liquid|aio|waterblock)", t):
        specs["cooling"] = "Liquid"

    tier = detect_condition_tier(title, description)
    if tier == "new":
        specs["item_state"] = "Brand New (جديد)"
    elif tier == "refurbished":
        specs["item_state"] = "Refurbished (مجدد)"
    return specs


_BUNDLE_TAGS = {"كمبيوتر مكتبي", "لابتوب", "كمبيوتر محمول", "تلفزيونات", "تلفزيونات وصوتيات", "شاشات"}
_STANDALONE_GPU_TAGS = {"ملحقات كمبيوتر"}

_BUNDLE_TITLE_PATTERNS = [
    r"(?<!\w)(?:pc|بي\s*سي|بي\s*سئ|تجميعه|كمبيوتر\s*كامل|كمبيوتر\s*قيمنق|جهاز\s*قيمنق|جهاز\s*كامل)(?!\w)",
    r"(?<!\w)(?:setup|سيت\s*اب|سيتاب|بكج\s*كامل|مع\s*كامل\s*ملحقاته|مع\s*شاشه)(?!\w)",
    r"(?<!\w)(?:laptop|لابتوب|لاب\s*توب|نوت\s*بوك|macbook|برو\s*ارت|proart|zephyrus|legion|omen|victus)(?!\w)",
    r"(?<!\w)(?:رايزن\s*[3579]|ryzen\s*[3579]|core\s*i[3579]|كور\s*i[3579])(?!\w)",
    r"(?<!\w)(?:qd-oled|oled\s*\d+|240hz|144hz|360hz|شاشه\s*قيمنق|مونيتور)(?!\w)",
]

_PC_COMPONENT_GROUPS = [
    r"(?<!\w)(?:cpu|معالج|المعالج|ryzen|i5|i7|i9|core\s*i\d)(?!\w)",
    r"(?<!\w)(?:motherboard|مذربورد|المذربورد|اللوحه\s*الام|b650|z790|z690|b550)(?!\w)",
    r"(?<!\w)(?:ddr4|ddr5|الرامات|رامات)(?!\w)",
    r"(?<!\w)(?:nvme|ssd|التخزين|هاردسك)(?!\w)",
    r"(?<!\w)(?:باور\s*سبلاي|psu|الكيس|case|تبريد\s*مائي)(?!\w)",
]


def detect_bundle(title: str, description: str, tags=None, category: str = "gpus") -> tuple[bool, str]:
    """Detect if a listing is a full PC / laptop / monitor bundle rather than a standalone GPU."""
    if category != "gpus":
        return False, ""
    t_title = normalize_text(title)
    t_desc = normalize_text(description)
    norm_tags = {normalize_text(tg) for tg in (tags or [])}

    # Explicit GPU-only title prefix like "كرت شاشة ..." is almost never a full PC
    starts_as_gpu = bool(re.match(r"^(?:للبيع\s*)?(?:كرت|كارت|بطاقه|gpu|rtx|gtx|rx)", t_title))

    # 1) Haraj section tags strongly identify desktop PCs / laptops / monitors
    if (norm_tags & {normalize_text(x) for x in _BUNDLE_TAGS}) and not (
        norm_tags & {normalize_text(x) for x in _STANDALONE_GPU_TAGS}
    ):
        if not starts_as_gpu:
            return True, "full PC / laptop / monitor (not a standalone GPU)"

    # 2) Title explicitly says PC / laptop / setup / monitor
    if any(re.search(p, t_title) for p in _BUNDLE_TITLE_PATTERNS):
        if not re.match(r"^(?:للبيع\s*)?(?:كرت\s*شاشه|كارت\s*شاشه)", t_title):
            return True, "full PC / laptop / setup bundle (not a standalone GPU)"

    # 3) Description lists 3+ other PC system components -> it's a full PC build
    comp_hits = sum(1 for p in _PC_COMPONENT_GROUPS if re.search(p, t_desc))
    if comp_hits >= 3 and not re.match(r"^(?:للبيع\s*)?(?:كرت\s*شاشه|كارت\s*شاشه)", t_title):
        return True, "full PC build listing (contains CPU/MB/RAM/SSD)"

    return False, ""


# --------------------------------------------------------------------------- #
# Electronics / General spec extraction
# --------------------------------------------------------------------------- #

_ELEC_TIERS = [
    ("Pro Max", [r"برو\s*ماكس", r"pro\s*max"]),
    ("Ultra", [r"الترا", r"ultra"]),
    ("Pro", [r"(?<!\w)برو(?!\w)", r"(?<!\w)pro(?!\w)"]),
    ("Plus", [r"(?<!\w)بلس(?!\w)", r"(?<!\w)plus(?!\w)"]),
    ("Slim", [r"(?<!\w)سليم(?!\w)", r"(?<!\w)slim(?!\w)"]),
    ("Digital", [r"ديجيتال", r"دجتل", r"بدون\s*شريط", r"digital"]),
    ("OLED", [r"(?<!\w)oled(?!\w)", r"اوليد"]),
    ("Air", [r"(?<!\w)اير(?!\w)", r"(?<!\w)air(?!\w)"]),
    ("Mini", [r"(?<!\w)ميني(?!\w)", r"(?<!\w)mini(?!\w)"]),
]


def extract_electronics_specs(title: str, description: str = "") -> dict:
    """Extract storage, RAM, battery health, edition/tier, and new/refurbished state."""
    specs = {}
    t_title = normalize_text(title)
    t_all = normalize_text(f"{title} {description}")

    # Sub-model tier (prefer title so a comparison in description doesn't mislabel)
    for label, pats in _ELEC_TIERS:
        if any(re.search(p, t_title) for p in pats):
            specs["edition"] = label
            break

    # Storage (64GB..4TB)
    m_tb = re.search(r"\b([1-4])\s*(?:tb|تيرا|تيرابايت)\b", t_all)
    m_gb = re.search(r"\b(64|128|256|512)\s*(?:gb|قيقا|جيجا|جيجا بايت)?\b", t_all)
    if m_tb:
        specs["storage"] = f"{m_tb.group(1)}TB"
    elif m_gb:
        # require unit or phone/console context so stray numbers don't trigger
        ctx = t_all[max(0, m_gb.start() - 20):m_gb.end() + 15]
        if re.search(r"(?:gb|قيقا|جيجا|مساحه|ذاكره|سعه|تخزين|ايفون|iphone|ipad|ايباد|جالكسي|galaxy|macbook|ps5)", ctx):
            specs["storage"] = f"{m_gb.group(1)}GB"

    # Battery health (phones/laptops)
    m_bat = re.search(r"(?:البطاريه|بطاريه|battery)[^\d]{0,12}(100|[5-9]\d)\s*%?", t_all)
    if m_bat:
        specs["battery"] = f"Battery {m_bat.group(1)}%"

    tier = detect_condition_tier(title, description)
    if tier == "new":
        specs["item_state"] = "Brand New (جديد)"
    elif tier == "refurbished":
        specs["item_state"] = "Refurbished (مجدد)"
    return specs


def battery_flaw(specs: dict):
    """Flag degraded battery (<80%) as a moderate flaw for electronics."""
    bat = (specs or {}).get("battery")
    if not bat:
        return None
    m = re.search(r"(\d+)", bat)
    if not m:
        return None
    pct = int(m.group(1))
    if pct < 80:
        return {"severity": "moderate", "issue": f"low battery health ({pct}%)", "kind": "battery"}
    return None


# --------------------------------------------------------------------------- #
# Relevance check: is this listing actually what the user searched for?
# --------------------------------------------------------------------------- #

def _name_re(name):
    return re.compile(r"(?<!\w)" + re.escape(normalize_text(name)) + r"(?![^\W\d_])")


def _other_car_names(spellings):
    """Normalized car model names that are NOT the searched car."""
    mine = {normalize_text(x) for x in spellings}
    out = set()
    groups = list(CAR_NAME_VARIANTS) + [al for _, (_, al) in MODELS.items()]
    for g in groups:
        ng = {normalize_text(x) for x in g}
        if ng & mine:
            continue
        out |= {n for n in ng if len(n) > 2}
    return out


def is_searched_car(title, description, spellings):
    """Decide if a listing is actually the car that was searched for."""
    if not spellings:
        return True, ""
    mine = [normalize_text(x) for x in spellings]
    t_title = normalize_text(title)
    t_desc = normalize_text(description)

    if any(m in t_title for m in mine):
        return True, ""

    if any(m in {normalize_text(x) for g in MAKE_NAME_VARIANTS for x in g} for m in mine):
        return True, ""

    others = _other_car_names(spellings)
    for o in others:
        if _name_re(o).search(t_title):
            return False, f"title is a different car ({o})"

    hits = [m for m in mine if m in t_desc]
    if not hits:
        return False, "doesn't mention the car"
    n_others = sum(1 for o in others if _name_re(o).search(t_desc))
    if n_others >= 2:
        return False, "description lists several different cars"
    first = min(t_desc.find(m) for m in hits)
    before = t_desc[max(0, first - 45):first].split()[-5:]
    if any(w in _SWAP_WORDS for w in before):
        return False, "only mentioned as a swap / example"
    return True, ""


def is_searched_item(title, description, spellings, category="cars", query_gpu=None):
    """Category-aware relevance check. Returns (is_match: bool, reason: str)."""
    if category == "cars":
        return is_searched_car(title, description, spellings)

    if not spellings:
        return True, ""
    t_title = normalize_text(title)
    t_desc = normalize_text(description)
    t_all = f"{t_title} {t_desc}"

    # Check if the ONLY mention of the search term is inside a swap phrase in title/desc
    # e.g. "qd-oled 2K 240hz ( اقبل البدل ب 4070 )"
    if category == "gpus" and query_gpu:
        q_num_m = re.search(r"\d{3,4}", query_gpu)
        q_num = q_num_m.group(0) if q_num_m else None
        listing_gpu = extract_gpu_model(title, description)
        # Swap in title: "(4070 اقبل البدل ب وفوق)" or "للبدل ب 4070"
        if any(w in t_title for w in ("بدل", "البدل", "للبدل", "ابدل")) and not re.match(
            r"^(?:للبيع\s*)?(?:كرت|كارت|gpu|rtx|gtx|rx|\d{4})", t_title
        ):
            return False, "swap offer (not selling the GPU)"
        if q_num:
            if listing_gpu and q_num in listing_gpu:
                return True, ""
            if q_num not in t_all:
                return False, f"doesn't mention {query_gpu}"
            # If title has a DIFFERENT GPU number (e.g. RTX 3060) and only desc mentions 4070
            title_gpu = extract_gpu_model(title, "")
            if title_gpu and q_num not in title_gpu:
                return False, f"title is a different GPU ({title_gpu})"
            return True, ""

    # General / electronics: match any spelling variant (or all significant tokens of query)
    mine = [normalize_text(x) for x in spellings if x.strip()]
    for m in mine:
        if m in t_title:
            if any(w in t_title for w in ("بدل", "البدل", "للبدل")) and t_title.find(m) > t_title.find("بدل"):
                return False, "mentioned as a swap in title"
            return True, ""

    # Token-based fallback for multi-word queries like "ايفون 15 برو" matching "ايفون 15برو"
    primary_tokens = [tok for tok in re.findall(r"[a-z0-9\u0621-\u064a]+", mine[0]) if len(tok) >= 2 or tok.isdigit()]
    if primary_tokens and all(tok in t_title for tok in primary_tokens):
        return True, ""

    # Check description (excluding swap mentions)
    hits = [m for m in mine if m in t_desc]
    if not hits and primary_tokens and all(tok in t_desc for tok in primary_tokens):
        hits = [primary_tokens[0]]
    if not hits:
        return False, "doesn't mention the searched item"
    first = min(t_desc.find(m) for m in hits)
    before = t_desc[max(0, first - 45):first].split()[-5:]
    if any(w in _SWAP_WORDS for w in before):
        return False, "only mentioned as a swap / compatibility note"
    return True, ""


# --------------------------------------------------------------------------- #
# Numeric extraction: year, mileage, price, bids
# --------------------------------------------------------------------------- #

_YEAR_IGNORE_BEFORE = re.compile(
    r"(?:استماره|الاستماره|فحص|الفحص|مجدد|تجديد|تنتهي|ينتهي|ضمان|فاتوره|منتهي)[^\n]{0,20}$"
)


def extract_year(text: str, title: str = ""):
    """Extract plausible car model year without grabbing registration renewal years."""
    t_all = normalize_text(f"{title} {text}" if title else text)
    # 1) Explicit "موديل YYYY" wins
    m = re.search(r"موديل\s*(19[8-9]\d|20[0-3]\d)", t_all)
    if m:
        return int(m.group(1))

    # 2) Year in the title (excluding expiry/renewal context)
    if title:
        t_title = normalize_text(title)
        for ym in re.finditer(r"\b(19[8-9]\d|20[0-3]\d)\b", t_title):
            before = t_title[max(0, ym.start() - 25):ym.start()]
            if not _YEAR_IGNORE_BEFORE.search(before):
                return int(ym.group(1))

    # 3) First year in text NOT preceded by registration/inspection/warranty renewal
    t = normalize_text(text)
    for ym in re.finditer(r"\b(19[8-9]\d|20[0-3]\d)\b", t):
        before = t[max(0, ym.start() - 25):ym.start()]
        if not _YEAR_IGNORE_BEFORE.search(before):
            return int(ym.group(1))
    return None


def extract_mileage_km(text: str):
    """Best-effort car mileage in km. Requires a mileage keyword nearby so prices
    like 'مطلوب 45 الف' are NEVER mistaken for 45,000 km."""
    t = normalize_text(text)
    # Warranty clauses ("ضمان 5 سنوات او 100 الف كيلو") describe the warranty
    # limit, not the odometer. Blank them out before looking for mileage.
    t = re.sub(r"(?:ضمان|الضمان|كفاله|الكفاله)[^\n]{0,45}", " ", t)
    # ...also the classic warranty wording on its own line: "5 سنوات او 100,000 كم"
    t = re.sub(r"\d+\s*(?:سنوات|سنين|سنه|years?)\s*(?:او|/|or)\s*\d[\d,.]*\s*(?:الف|k)?\s*(?:كم|كيلو|km)", " ", t)
    # Note: normalize_text converts ممشى -> ممشي
    km_word = r"(?:ممشي|الممشي|ماشي|ماشيه|عداد|العداد|mileage)"
    # 1) Keyword BEFORE number + الف/k: "ماشي 150 الف", "الممشي 95.5 الف", "عداد 120k"
    m = re.search(km_word + r"[^\d\n]{0,12}(\d+(?:[.,]\d+)?)\s*(?:الف|الاف|k)\b", t)
    if m:
        raw = m.group(1).replace(",", "")
        num = float(raw)
        if 1 <= num <= 1500:
            return int(round(num * 1000))
    # 2) Number + الف/k directly followed by كم/km: "150 الف كم", "120k km"
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:الف|الاف|k)\s*(?:كم|كيلو|km)\b", t)
    if m:
        num = float(m.group(1).replace(",", ""))
        if 1 <= num <= 1500:
            return int(round(num * 1000))
    # 3) Keyword BEFORE full number: "ماشي 150000", "عداد 120,000"
    m = re.search(km_word + r"[^\d\n]{0,10}(\d[\d,]{3,6})(?!\s*(?:ريال|sar))", t)
    if m:
        val = int(m.group(1).replace(",", ""))
        if 5_000 <= val <= 1_500_000:
            return val
    # 4) Full number directly followed by كم/km: "150000 كم"
    m = re.search(r"\b(\d[\d,]{3,6})\s*(?:كم|كيلو|km)\b", t)
    if m:
        val = int(m.group(1).replace(",", ""))
        if 5_000 <= val <= 1_500_000:
            return val
    return None


def _parse_num_with_unit(num_str: str, has_thousand_word: bool) -> int | None:
    """Parse '50,000' -> 50000, '50.000' -> 50000, '25.5' + الف -> 25500."""
    s = num_str.strip()
    if not s:
        return None
    if has_thousand_word:
        # "25.5 الف" -> 25500; "1.5 الف" -> 1500; "50,000 الف" shouldn't happen but handle gracefully
        s_clean = s.replace(",", ".")
        if re.fullmatch(r"\d+\.\d{1,2}", s_clean):
            return int(round(float(s_clean) * 1000))
        digits = re.sub(r"\D", "", s)
        return int(digits) * 1000 if digits else None
    # No thousand word: dots/commas followed by 3 digits are thousands separators
    if re.fullmatch(r"\d+(?:[.,]\d{3})+", s):
        return int(re.sub(r"\D", "", s))
    if re.fullmatch(r"\d+\.\d{1,2}", s):
        return int(round(float(s)))
    digits = re.sub(r"\D", "", s)
    return int(digits) if digits else None


_PRICE_IGNORE_BEFORE = re.compile(
    r"(?:سعرها?\s*جديد|سعر\s*الجديد|بالوكاله|في\s*الوكاله|في\s*جرير|في\s*امازون|"
    r"سعرها?\s*في|سعره\s*الاصلي|دفعت\s*عليها?|صارف\s*عليها?|تكلفه\s*الصيانه|"
    r"قسط|القسط|اقساط|دفعه\s*اخيره|متبقي)[^\d\n]{0,18}$"
)

_PLACEHOLDER_PRICES = {123456, 1234567, 111111, 999999, 9999999}

_GPU_MODEL_NUMS = {
    1060, 1070, 1080, 1650, 1660, 2060, 2070, 2080, 3050, 3060, 3070, 3080, 3090,
    4050, 4060, 4070, 4080, 4090, 5060, 5070, 5080, 5090,
    6600, 6650, 6700, 6750, 6800, 6900, 6950, 7600, 7700, 7800, 7900, 9070,
}


def extract_price_sar(
    text: str,
    given_price=None,
    category: str = "cars",
    min_price: int | None = None,
    max_price: int | None = None,
    bare_means_thousands: bool | None = None,
):
    """Return asking/bid price in SAR, adapted to the category.

    Improvements over the original parser:
      - Category-aware price bounds (cars >= 3000, GPUs >= 150, electronics >= 50, general >= 20).
      - Bare numbers < 1000 are treated as thousands ONLY for cars (never turns a 850 SAR GPU into 850,000!).
      - Ranks asking-price keywords (مطلوب / الحد / حدي / نهائي / السعر) above bids (السوم) and bare ريال,
        so 'سعرها جديد 140 الف ومطلوب 60 الف' returns 60,000 instead of 140,000!
      - Ignores retail/new/spent-on-maintenance prices.
    """
    prof = get_category(category)
    lo = prof.min_price if min_price is None else min_price
    hi = prof.max_price if max_price is None else max_price
    bare_k = prof.bare_means_thousands if bare_means_thousands is None else bare_means_thousands

    if given_price:
        try:
            gp = int(str(given_price).replace(",", "").strip())
            if lo <= gp <= hi and gp not in _PLACEHOLDER_PRICES:
                return gp
        except (TypeError, ValueError):
            pass

    t = normalize_text(text)
    # Strip phone numbers before scanning
    t = re.sub(r"\b0?5\d[\s\-]?\d{3}[\s\-]?\d{4}\b", " ", t)

    # Scored candidates: list of (priority, val)
    scored: list[tuple[int, int]] = []

    def consider(val, prio, num_start, match_end):
        if val is None or not (lo <= val <= hi) or val in _PLACEHOLDER_PRICES:
            return
        before = t[max(0, num_start - 35):num_start]
        if _PRICE_IGNORE_BEFORE.search(before):
            return
        # Don't grab GPU model numbers unless followed by ريال/SAR
        after = t[match_end:match_end + 12]
        if category in ("gpus", "electronics") and val in _GPU_MODEL_NUMS:
            if not re.search(r"^\s*(?:ريال|﷼|sar)", after):
                if re.search(r"(?:rtx|gtx|rx|كرت|كارت|geforce|radeon)\s*$", before):
                    return
        scored.append((prio, val))

    # Priority 4: strongest explicit seller ask (مطلوب, الحد, حدي, نهائي, للبيع ب)
    strong_ask_ctx = r"(?:مطلوب|الحد|حدي|نهائي|السعر\s*النهائي|للبيع\s*ب|البيع\s*ب|البيع)"
    for m in re.finditer(strong_ask_ctx + r"[^\d\n]{0,16}(\d[\d\.,]*)\s*(الف|الاف|k)?", t):
        val = _parse_num_with_unit(m.group(1), bool(m.group(2)))
        if val is not None and not m.group(2) and bare_k and val < 1000:
            val *= 1000
        consider(val, 4, m.start(1), m.end())

    # Priority 3: general price label (السعر, بسعر, سعره, سعرها, سعر الكرت)
    price_lbl_ctx = r"(?:بسعر|السعر|سعره|سعرها|سعر\s*الكرت|سعر\s*الجهاز)"
    for m in re.finditer(price_lbl_ctx + r"[^\d\n]{0,16}(\d[\d\.,]*)\s*(الف|الاف|k)?", t):
        val = _parse_num_with_unit(m.group(1), bool(m.group(2)))
        if val is not None and not m.group(2) and bare_k and val < 1000:
            val *= 1000
        consider(val, 3, m.start(1), m.end())

    # Priority 2: explicit bid keywords in description (السوم, سيم, مسوم)
    bid_ctx = r"(?:السوم\s*واصل|وصل\s*السوم|اخر\s*سوم|السوم|سوم|سيم|مسوم)"
    for m in re.finditer(bid_ctx + r"[^\d\n]{0,16}(\d[\d\.,]*)\s*(الف|الاف|k)?", t):
        val = _parse_num_with_unit(m.group(1), bool(m.group(2)))
        if val is not None and not m.group(2) and bare_k and val < 1000:
            val *= 1000
        consider(val, 2, m.start(1), m.end())

    # Priority 1: number directly followed by ريال / ﷼ / SAR
    for m in re.finditer(r"(\d[\d\.,]*)\s*(الف|الاف|k)?\s*(?:ريال|﷼|sar)\b", t):
        val = _parse_num_with_unit(m.group(1), bool(m.group(2)))
        consider(val, 1, m.start(1), m.end())

    # Priority 1: "ب 45 الف"
    for m in re.finditer(r"(?<!\w)ب\s*(\d[\d\.,]*)\s*(الف|الاف|k)\b", t):
        val = _parse_num_with_unit(m.group(1), True)
        consider(val, 1, m.start(1), m.end())

    if not scored:
        return None
    best_prio = max(p for p, _ in scored)
    best_vals = [v for p, v in scored if p == best_prio]
    # For explicit asking prices (prio 3), if multiple exist, prefer the last/lower reasonable asking?
    # Usually there is 1, or "السعر 25000 قابل" -> max within same priority ignores stray tiny numbers.
    return max(best_vals)


# Comments matching these are questions, mileage talk, seller limits, or swap offers - NOT bids!
_NON_BID_COMMENT_RE = re.compile(
    r"(?:؟|\?|بكم|كم\s*حد|كم\s*السوم|كم\s*ماشي|كم\s*ممشي|ممشي|ماشي|عداد|"
    r"الحد|حدي|حدك|مطلوب|تقبل\s*البدل|للبدل|ابدل|كم\s*عليه|موقعك|وين\s*موقعك)"
)


def extract_top_bid(
    comments,
    seller_author: str | None = None,
    category: str = "cars",
    min_price: int | None = None,
    max_price: int | None = None,
    bare_means_thousands: bool | None = None,
):
    """Estimate the current top bid (SAR) from comment bodies (or comment dicts).

    Fixes Bug #4 from IMPROVEMENTS.md:
      - Skips seller's own comments when author metadata is available.
      - Skips questions, mileage mentions, seller limit mentions, and swap comments.
      - Strips phone numbers WITH spaces/dashes ('050 123 4567').
      - Category-aware bounds and thousands scaling (never scales GPU bids <1000 by 1000!).
      - Ignores GPU model numbers & model years inside comments.
    """
    prof = get_category(category)
    lo = prof.min_price if min_price is None else min_price
    hi = prof.max_price if max_price is None else max_price
    bare_k = prof.bare_means_thousands if bare_means_thousands is None else bare_means_thousands

    raw_values = []
    for item in comments or []:
        if isinstance(item, dict):
            if seller_author and item.get("author") and item["author"] == seller_author:
                continue
            body = item.get("body") or ""
        else:
            body = str(item or "")

        t = normalize_text(body)
        if not t or _NON_BID_COMMENT_RE.search(t):
            continue

        # Strip phone numbers (with or without spaces/dashes)
        t = re.sub(r"\b0?5\d[\s\-]?\d{3}[\s\-]?\d{4}\b", " ", t)
        t = re.sub(r"\b0\d{9}\b", " ", t)
        # Strip explicit model numbers (e.g. "rtx 4070", "موديل 2019")
        t = re.sub(r"\b(?:rtx|gtx|rx)\s*\d{3,4}\b", " ", t)
        t = re.sub(r"موديل\s*\d{4}\b", " ", t)

        # Numeric bids
        for m in re.finditer(r"(\d[\d,\.]*)\s*(الف|الاف|k)?", t):
            has_k = bool(m.group(2))
            val = _parse_num_with_unit(m.group(1), has_k)
            if val is None:
                continue
            if category in ("gpus", "electronics") and val in _GPU_MODEL_NUMS and not has_k:
                continue
            if not has_k and bare_k and val < 1000:
                val *= 1000
            raw_values.append(val)

        # Spelled-out Arabic bids ("بثلاث واربعين" = 43 -> 43,000 for cars; "الف وخمسميه" = 1500)
        for val in _arabic_words_to_numbers(t):
            if bare_k and val < 1000:
                val *= 1000
            raw_values.append(val)

    best = None
    for val in raw_values:
        if lo <= val <= hi and val not in _PLACEHOLDER_PRICES:
            best = val if best is None else max(best, val)
    return best


# Arabic spelled-out numbers (normalized forms, after normalize_text).
_AR_UNITS = {
    "واحد": 1, "وحده": 1, "احد": 1, "اثنين": 2, "اثنتين": 2, "ثنتين": 2, "اثنان": 2,
    "ثلاث": 3, "ثلاثه": 3, "اربع": 4, "اربعه": 4, "خمس": 5, "خمسه": 5,
    "ست": 6, "سته": 6, "سبع": 7, "سبعه": 7, "ثمان": 8, "ثمانيه": 8, "ثماني": 8,
    "تسع": 9, "تسعه": 9,
}
_AR_TENS = {
    "عشر": 10, "عشره": 10, "عشرين": 20, "ثلاثين": 30, "اربعين": 40, "خمسين": 50,
    "ستين": 60, "سبعين": 70, "ثمانين": 80, "تسعين": 90,
}
_AR_HUNDREDS = {
    "ميه": 100, "مئه": 100, "مايه": 100, "مية": 100, "ميتين": 200, "مئتين": 200,
    "ثلاثميه": 300, "اربعميه": 400, "خمسميه": 500, "ستميه": 600,
    "سبعميه": 700, "ثمانميه": 800, "تسعميه": 900,
}
_AR_THOUSANDS = {"الف": 1000, "الفين": 2000, "الاف": 1000}


def _arabic_words_to_numbers(t):
    """Find spelled-out Arabic numbers in normalized text, return their values.

    Handles 'بثلاث واربعين' (43), 'خمسين' (50), 'الف وخمسميه' (1500),
    'الفين وميتين' (2200), 'خمسين الف' (50,000).
    """
    tokens = [tok for tok in re.split(r"[\s،]+|و", t) if tok]
    results, val, active = [], 0, False

    def flush():
        nonlocal val, active
        if active and val > 0:
            results.append(val)
        val, active = 0, False

    for tok in tokens:
        cand = tok
        if cand not in _AR_UNITS and cand not in _AR_TENS and cand not in _AR_HUNDREDS \
                and cand not in _AR_THOUSANDS and cand.startswith("ب"):
            cand = cand[1:]
        if cand in _AR_HUNDREDS:
            val += _AR_HUNDREDS[cand]
            active = True
        elif cand in _AR_TENS:
            val += _AR_TENS[cand]
            active = True
        elif cand in _AR_UNITS:
            val += _AR_UNITS[cand]
            active = True
        elif cand in _AR_THOUSANDS:
            if cand == "الفين":
                val += 2000
            else:
                val = (val or 1) * 1000
            active = True
        else:
            flush()
    flush()
    return results


# --------------------------------------------------------------------------- #
# Red-flag scan (category-aware, whole-word + negation guards)
# --------------------------------------------------------------------------- #

# Kept as module-level aliases for backwards compatibility
RED_FLAGS = CAR_RED_FLAGS
POSITIVE_SIGNALS = CAR_POSITIVES

NEGATIONS = {
    "repainted (رش / صبغ)": ["بدون رش", "ما فيه رش", "ماعليه رش", "بدون صبغ", "رش الوكاله"],
    "minor accident (حادث / خبطة)": ["بدون حوادث", "ما فيه حوادث", "ماعليه حوادث", "خاليه من الحوادث", "ماعليه حادث"],
}

_PREFIXES = ("وال", "بال", "لل", "ال", "و", "ب", "ل")
_NEVER_MATCH = {"ورشه", "الورشه", "للورشه", "بالورشه", "الورش", "للورش", "ورشات"}

_NEG_WORDS = {
    "بدون", "بلا", "ولا", "لا", "ليس", "ليست", "مو", "مب", "غير",
    "مافي", "مافيه", "مافيها", "ماعليه", "ماعليها", "مابه", "مابها",
    "ابدا", "خالي", "خاليه", "لم", "ما",
}
_NEG_FILLERS = {
    "اي", "يوجد", "توجد", "فيه", "فيها", "عليه", "عليها", "به", "بها",
    "وجود", "نهائيا", "ابدا", "من", "سبق", "يستخدم", "تستخدم", "تم", "يتم",
}
_MA_PREPS = {"فيه", "في", "فيها", "عليه", "عليها", "به", "بها", "انفك", "قد", "سبق"}
_FREE_OF = {"خالي", "خاليه", "نظيف", "نظيفه", "سليم", "سليمه"}


def _tokens(t):
    """Normalized text -> list of letter-only words (punctuation/digits dropped)."""
    return re.findall(r"[^\W\d_]+", t)


def _forms(tok):
    """The word itself plus the word with one common prefix removed."""
    out = {tok}
    for p in _PREFIXES:
        if tok.startswith(p) and len(tok) - len(p) >= 2:
            out.add(tok[len(p):])
    return out


def _build_flaw_words(red_flags):
    return {normalize_text(k).split()[0] for _, _, kws in red_flags for k in kws}


_CAR_FLAW_WORDS = _build_flaw_words(CAR_RED_FLAGS)


def _negated(tokens, i, flaw_words=_CAR_FLAW_WORDS):
    """Is the keyword starting at tokens[i] preceded by a 'not'?"""
    def neg(j):
        if j < 0:
            return False
        # Avoid treating "ما شاء الله" or "ما عدا" as negation
        if tokens[j] == "ما":
            nxt = tokens[j + 1] if j + 1 < len(tokens) else ""
            if nxt in ("شاء", "عدا", "عدي"):
                return False
        return bool(_forms(tokens[j]) & _NEG_WORDS)

    prev1 = tokens[i - 1] if i >= 1 else ""
    prev2 = tokens[i - 2] if i >= 2 else ""
    prev3 = tokens[i - 3] if i >= 3 else ""
    if neg(i - 1):
        # Don't let "ما" right before a noun without prep trigger wrongly except specific verbs/negated phrases
        if prev1 == "ما" and tokens[i] not in ("انفك", "انفتح", "يشتغل", "يعمل", "يعطي", "دخل", "دخله", "جاه"):
            pass
        else:
            return True
    if neg(i - 2) and prev1 in _NEG_FILLERS:
        return True
    if prev2 == "ما" and prev1 in _MA_PREPS:
        return True
    if prev3 == "ما" and prev2 in _MA_PREPS and prev1 in _NEG_FILLERS:
        return True
    if neg(i - 3) and prev2 in _NEG_FILLERS and prev1 in _NEG_FILLERS:
        return True
    if prev1 == "من" and (_forms(prev2) & _FREE_OF):
        return True
    if (
        i >= 1
        and tokens[i].startswith("و")
        and (_forms(prev1) & flaw_words)
        and _negated(tokens, i - 1, flaw_words)
    ):
        return True
    return False


def find_keyword(tokens, phrase, flaw_words=_CAR_FLAW_WORDS):
    """Index of the first NON-negated whole-word occurrence of `phrase` in `tokens`, or None."""
    words = normalize_text(phrase).split()
    n = len(words)
    if not n:
        return None
    for i in range(len(tokens) - n + 1):
        if tokens[i] in _NEVER_MATCH:
            continue
        if words[0] not in _forms(tokens[i]):
            continue
        if any(words[k] not in _forms(tokens[i + k]) for k in range(1, n)):
            continue
        # "رش الوكاله" = factory paint, not a repaint
        nxt = tokens[i + n] if i + n < len(tokens) else ""
        if nxt in ("الوكاله", "وكاله") and words[0] in ("رش", "رشه", "صبغ", "دهان"):
            continue
        # "مكسور السرعه" = factory overclocked (OC), NOT physically broken!
        if words[0] in ("مكسور", "مكسوره") and nxt in ("السرعه", "سرعه"):
            continue
        # "الكراتين الاصليه للقطع" / "فواتير للقطع" = boxes/invoices for PC components, NOT "broken for parts"
        prev = tokens[i - 1] if i >= 1 else ""
        if words == ["للقطع"] and prev in ("كراتين", "الكراتين", "الاصليه", "فواتير", "الفواتير", "ضمان", "اسعار", "مواصفات", "صور"):
            continue
        if _negated(tokens, i, flaw_words):
            continue
        return i
    return None


def has_keyword(text_or_tokens, phrases, flaw_words=_CAR_FLAW_WORDS):
    toks = text_or_tokens if isinstance(text_or_tokens, list) else _tokens(normalize_text(text_or_tokens))
    return any(find_keyword(toks, p, flaw_words) is not None for p in phrases)


# High mileage thresholds (cars only)
HIGH_MILEAGE_KM = 200_000
VERY_HIGH_MILEAGE_KM = 300_000
HIGH_KM_PER_YEAR = 30_000


def mileage_flag(km, year, today_year=None):
    """Return a 'moderate' flaw dict for high mileage, or None."""
    try:
        km = int(km)
    except (TypeError, ValueError):
        return None
    if km < 100_000:
        return None
    today_year = today_year or datetime.date.today().year
    age = None
    try:
        age = max(1, today_year - int(year))
    except (TypeError, ValueError):
        pass
    per_year = km / age if age else None
    if km >= VERY_HIGH_MILEAGE_KM:
        label = f"very high mileage (ممشى عالي جدا): {km:,} km"
    elif km >= HIGH_MILEAGE_KM:
        label = f"high mileage (ممشى عالي): {km:,} km"
    elif per_year and per_year > HIGH_KM_PER_YEAR:
        label = f"high mileage for its age (ممشى عالي): {km:,} km, ~{per_year:,.0f} km/year"
    else:
        return None
    return {"severity": "moderate", "issue": label, "kind": "mileage"}


def add_mileage_flag(flags, km, year):
    """Add the mileage flaw to a scan_flags() result (in place)."""
    f = mileage_flag(km, year)
    if f and not any(x.get("kind") == "mileage" for x in flags["red_flags"]):
        flags["red_flags"].append(f)
        if flags["rule_condition"] in ("good", "unknown"):
            flags["rule_condition"] = "fair"
    return flags


def scan_flags(text: str, category: str = "cars"):
    """Return dict with red_flags, positives, and derived rule_condition for `category`."""
    prof = get_category(category)
    t = normalize_text(text)

    positives = [
        name for name, kws in prof.positive_signals
        if any(normalize_text(k) in t for k in kws)
    ]

    toks = _tokens(t)
    flaw_words = _build_flaw_words(prof.red_flags)
    red = []
    for severity, name, kws in prof.red_flags:
        if has_keyword(toks, kws, flaw_words):
            red.append({"severity": severity, "issue": name})

    has_major = any(f["severity"] == "major" for f in red)
    has_moderate = any(f["severity"] == "moderate" for f in red)

    if has_major:
        condition = "salvage"
    elif has_moderate:
        condition = "fair"
    elif positives:
        condition = "good"
    else:
        condition = "unknown"

    return {
        "red_flags": red,
        "positives": positives,
        "has_major_flaw": has_major,
        "rule_condition": condition,
    }


# --------------------------------------------------------------------------- #
# Parts / not-a-complete-item detection (category-aware!)
# --------------------------------------------------------------------------- #

PARTS_KEYWORDS = [
    "قطع غيار", "للتشليح", "تشليح", "بقطع",
    "غيار مستعمل", "قطع مستعمله", "بودي كامل", "نص بودي",
    "الرجيع", "رجيع", "الفك والتركيب", "فك وتركيب", "تركيب ورجيع",
]

NON_CAR_PARTS_KEYWORDS = [
    "قطع غيار", "للتشليح", "تشليح", "للقطع", "للصيانه", "for parts",
]

PART_PLURALS = {"مكاين", "مكائن", "محركات", "قيرات", "جيرات", "جنوط", "كفرات", "قطع"}
STOCK_OPENERS = {"يوجد", "يتوفر", "متوفر", "متوفره", "لدينا", "نوفر", "عندنا"}

PART_NAMES = {
    "رفرف", "كبوت", "صدام", "صدامات", "مقصوره", "جنوط", "جنط", "كفرات", "كفر",
    "دينمو", "دركسون", "رديتر", "كمبروسر", "طرمبه", "شمعات", "شمعه", "ستوب",
    "طبلون", "كراسي", "بوكس", "شبك", "شاشه", "مسجل", "ريموت", "بصمه",
    "مرتبه", "مراتب", "مراوح", "قفل", "شنطه", "بخاخات", "مسطره", "ديكورات",
    "طيس", "اصطابات", "مرايا", "مرايه", "زجاج", "بطاريه", "كمبيوتر",
    "دبه", "مساعدات", "مساعد", "مقص", "علبه", "دريشه", "هوك", "يايات", "فحمات",
    "مكينه", "مكاين", "مكائن", "محرك", "محركات", "كت", "دعاميات", "طقم",
    "فلتر", "فلاتر", "حساس", "حساسات", "سنسر", "كشاف", "كشافات", "شماسات", "شماس",
    "مثبت", "مفتاح", "مفاتيح", "مفاتح", "كويلات", "كويل", "برجكتر", "اسطب", "انوار",
    "نور", "اغطيه", "غطيان", "ايرباق", "قير", "جير", "عصا", "ديكور", "تكييف",
    "منافذ", "منفذ", "شاحن", "كاميرا", "شاشات",
}

# Accessory-only titles for electronics/GPUs (e.g. a phone case or GPU riser cable, not the device itself)
_ACCESSORY_PREFIXES = {
    "كفر", "جراب", "كفرات", "حمايه", "لزقه", "شاشه حمايه", "سلك", "كيبل", "كابل",
    "شاحن", "ادابتر", "محول", "حامل", "ستاند", "كرتون", "علبه", "غلاف", "مروحه", "مراوح",
}


def detect_parts(title: str, description: str, category: str = "cars") -> bool:
    """True if the listing is spare parts / accessory-only / broken for parts."""
    t_title = normalize_text(title)
    t_all = normalize_text(f"{title} {description}")

    if category != "cars":
        if has_keyword(_tokens(t_all), NON_CAR_PARTS_KEYWORDS):
            return True
        # For GPUs: a listing starting with "مراوح" / "كابل" / "كرتون" / "قاعده" is an accessory, not a GPU
        if category == "gpus":
            toks = t_title.split()
            if toks and toks[0] in _ACCESSORY_PREFIXES:
                return True
        return False

    if has_keyword(_tokens(t_all), PARTS_KEYWORDS):
        return True
    tokens = t_title.split()
    if any(tok in PART_NAMES for tok in tokens[:2]):
        return True
    plurals = {normalize_text(p) for p in PART_PLURALS}
    if any(tok in plurals for tok in tokens):
        return True
    if tokens and tokens[0] in STOCK_OPENERS:
        if any(tok in PART_NAMES or tok in plurals for tok in tokens[1:5]):
            return True
    return False


def tags_indicate_parts(tags, category: str = "cars") -> bool:
    """Category-aware tag check. Notably, 'ملحقات كمبيوتر' is NOT parts in GPU/electronics mode!"""
    prof = get_category(category)
    for tg in tags or []:
        n = normalize_text(tg)
        for bad in prof.parts_tags:
            if normalize_text(bad) in n:
                return True
    return False


# --------------------------------------------------------------------------- #
# Already sold (تم البيع)
# --------------------------------------------------------------------------- #

_SOLD_PATTERNS = [r"تم\s*البيع", r"تم\s*بيع(?:ه|ها)?", r"مباعه?", r"انباع(?:ت)?", r"sold"]
_SOLD_NEGATION = r"(?:لم|ما|ماتم|لا|غير)\s*"


def detect_sold(title: str, description: str = "") -> bool:
    """True if the listing says the item is already sold."""
    for text in (title, description):
        t = normalize_text(text)
        for p in _SOLD_PATTERNS:
            for m in re.finditer(r"(?<!\w)" + p + r"(?!\w)", t):
                before = t[max(0, m.start() - 6):m.start()]
                if re.search(_SOLD_NEGATION + r"$", before):
                    continue
                return True
    return False


# --------------------------------------------------------------------------- #
# Car specs: gearbox, doors, engine, fuel, trim, origin, drive
# --------------------------------------------------------------------------- #

_GEAR_API = {"AUTO": "Automatic", "AUTOMATIC": "Automatic", "MANUAL": "Manual"}
_FUEL_API = {
    "GASOLINE": "Petrol", "PETROL": "Petrol", "DIESEL": "Diesel",
    "HYBRID": "Hybrid", "ELECTRIC": "Electric",
}
_TRIM_CODES = [
    "GXR", "VXR", "GXL", "GLS", "GLX", "EXR", "LTZ", "XLE", "VX", "GX",
    "GL", "LT", "LS", "LE", "SE", "XLI", "GLI", "SLT", "SLE",
    "LIMITED", "PLATINUM", "DENALI", "SPORT", "SIGNATURE",
]


def _has(t, *words):
    return any(re.search(r"(?<!\w)" + w + r"(?!\w)", t) for w in words)


def extract_specs(text: str, gear=None, fuel=None, category: str = "cars", title: str = "") -> dict:
    """Extract category-appropriate key specs for display and grouping."""
    if category == "gpus":
        return extract_gpu_specs(title or text, text if title else "")
    if category in ("electronics", "general"):
        return extract_electronics_specs(title or text, text if title else "")

    t = normalize_text(text)
    up = (text or "").upper()
    specs = {}

    g = _GEAR_API.get(str(gear or "").upper())
    if not g:
        if _has(t, r"(?:قير|جير)\s*(?:عادي|يدوي)", "مانيوال", "manual", r"عادي\s*قير"):
            g = "Manual"
        elif _has(t, "اوتوماتيك", "اتوماتيك", "اوتوماتك", "اوتو", "automatic", "auto"):
            g = "Automatic"
    if g:
        specs["gearbox"] = g

    if _has(t, "ربع"):
        specs["body"] = "3-door (ربع)"
    elif _has(t, "غمارتين", r"دبل\s*كابين(?:ه)?"):
        specs["body"] = "Double cab (غمارتين)"
    elif _has(t, "غماره", r"سنقل\s*كابين(?:ه)?"):
        specs["body"] = "Single cab (غمارة)"
    elif _has(t, r"5\s*ابواب", r"خمس(?:ه)?\s*ابواب", "طويل"):
        specs["body"] = "5-door"

    m = re.search(r"(?<![\d.,])([1-8]\.\d)(?![\d.,])(?!\s*(?:الف|ريال|k|%))", t)
    eng = f"{m.group(1)}L" if m else None
    cyl = None
    mv = re.search(r"(?<!\w)v\s?(6|8|12)(?!\w)", t)
    mc = re.search(r"(\d{1,2})\s*سلندر|سلندر\s*(\d{1,2})", t)
    if mv:
        cyl = f"V{mv.group(1)}"
    elif mc:
        n = mc.group(1) or mc.group(2)
        if n in ("3", "4", "5", "6", "8", "12"):
            cyl = f"{n}-cyl"
    if eng or cyl:
        specs["engine"] = " ".join(x for x in (eng, cyl) if x)

    f = _FUEL_API.get(str(fuel or "").upper())
    if not f:
        if _has(t, "ديزل", "diesel"):
            f = "Diesel"
        elif _has(t, "هايبرد", "هايبريد", "hybrid"):
            f = "Hybrid"
    if f and f != "Petrol":
        specs["fuel"] = f

    trim = None
    if _has(t, r"فل\s*كامل", r"فل\s*الفل", r"full\s*option"):
        trim = "Full option (فل كامل)"
    elif _has(t, r"نص\s*فل", r"نصف\s*فل"):
        trim = "Mid (نص فل)"
    elif _has(t, "ستاندر", "استاندر", "standard"):
        trim = "Standard (ستاندر)"
    code = next(
        (c for c in _TRIM_CODES if re.search(r"(?<![A-Z0-9])" + c + r"(?![A-Z0-9])", up)),
        None,
    )
    if code:
        trim = f"{code}" + (f" · {trim}" if trim else "")
    if trim:
        specs["trim"] = trim

    if _has(t, "سعودي", r"وكاله\s*سعوديه", r"عبداللطيف\s*جميل"):
        specs["origin"] = "Saudi spec (سعودي)"
    elif _has(t, "خليجي"):
        specs["origin"] = "GCC spec (خليجي)"
    elif _has(t, "وارد", "امريكي", "كندي", r"ياباني\s*وارد"):
        specs["origin"] = "Imported (وارد)"

    if _has(t, r"دفع\s*رباعي", "4x4", "4wd", "awd", "دبل"):
        specs["drive"] = "4x4"

    return specs


# --------------------------------------------------------------------------- #
# Repost deduplication
# --------------------------------------------------------------------------- #

def deduplicate_reposts(listings: list[dict]) -> tuple[list[dict], int]:
    """Drop obvious reposts (same seller + same price + same normalized title prefix,
    or identical title + price + city + mileage). Keeps the newest/first seen."""
    seen_keys = set()
    kept = []
    dropped = 0
    for lst in listings:
        t_norm = re.sub(r"\s+", " ", normalize_text(lst.get("title", "")))[:48]
        price = lst.get("price_sar")
        author = normalize_text(lst.get("author") or "")
        city = normalize_text(lst.get("city") or "")
        km = lst.get("mileage_km")

        keys = []
        if author and t_norm:
            keys.append(("author", author, t_norm, price))
        if t_norm and price and city:
            keys.append(("exact", t_norm, price, city, km))

        if any(k in seen_keys for k in keys):
            dropped += 1
            continue
        for k in keys:
            seen_keys.add(k)
        kept.append(lst)
    return kept, dropped


# --------------------------------------------------------------------------- #
# Main parser
# --------------------------------------------------------------------------- #

def parse_listing(raw: dict, category: str = "cars") -> dict:
    """Normalize one raw listing (from scraper or sample file) into a standard shape."""
    prof = get_category(category)
    title = raw.get("title", "") or ""
    desc = raw.get("description", "") or ""
    text = f"{title} {desc}".strip()

    make = raw.get("make") or None
    model = raw.get("model") or None
    year = None
    mileage = None

    if prof.uses_year_mileage:
        if not make or not model:
            dm_make, dm_model = detect_make_model(text)
            make = make or dm_make
            model = model or dm_model
        year = raw.get("year") or extract_year(desc, title=title)
        mileage = raw.get("mileage_km") or extract_mileage_km(text)

    specs = extract_specs(desc if not prof.uses_year_mileage else text,
                          raw.get("gear"), raw.get("fuel"),
                          category=category, title=title)
    condition_tier = detect_condition_tier(title, desc)
    flags = scan_flags(text, category=category)

    if prof.uses_year_mileage:
        flags = add_mileage_flag(flags, mileage, year)
    elif category == "electronics":
        bf = battery_flaw(specs)
        if bf:
            flags["red_flags"].append(bf)
            if flags["rule_condition"] in ("good", "unknown"):
                flags["rule_condition"] = "fair"

    is_bundle, bundle_reason = detect_bundle(title, desc, raw.get("tags"), category=category)
    is_wtb = detect_wtb(title, desc)
    is_financing = detect_financing(title, desc) if category == "cars" else False

    # Compute grouping / variant keys
    variant_key = None
    group_key = model
    if category == "gpus":
        gpu_model = specs.get("gpu_model") or extract_gpu_model(title, desc)
        if gpu_model:
            model = model or gpu_model
            variant_key = gpu_model
            # Base family for fallback (e.g. "RTX 4070 Ti SUPER" -> "RTX 4070")
            m_base = re.match(r"^((?:RTX|GTX|RX|ARC)\s+[AB]?\d{3,4})", gpu_model)
            group_key = m_base.group(1) if m_base else gpu_model
    elif category == "electronics":
        # Variant key is finalized in pipeline once search_term is known,
        # but store sub-tier & storage cleanly in specs.
        pass

    price_val = extract_price_sar(
        text,
        raw.get("price_sar") or raw.get("price"),
        category=category,
    )

    return {
        "id": raw.get("id"),
        "url": raw.get("url"),
        "city": raw.get("city"),
        "author": raw.get("author"),
        "post_date": raw.get("post_date") or raw.get("date"),
        "tags": raw.get("tags") or [],
        "category": category,
        "title": title,
        "description": desc,
        "make": make,
        "model": model,
        "group_key": group_key,
        "variant_key": variant_key,
        "year": year,
        "mileage_km": mileage,
        "condition_tier": condition_tier,
        "price_sar": price_val,
        "is_parts": (
            detect_parts(title, desc, category=category)
            or tags_indicate_parts(raw.get("tags"), category=category)
        ),
        "is_bundle": is_bundle,
        "bundle_reason": bundle_reason,
        "is_wtb": is_wtb,
        "is_financing": is_financing,
        "flags": flags,
        "is_sold": detect_sold(title, desc),
        "specs": specs,
        "images": raw.get("images") or [],
    }
