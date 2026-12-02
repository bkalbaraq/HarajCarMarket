"""
categories.py
-------------
Domain profiles so the Haraj Deal Finder works cleanly across cars, graphics
cards (GPUs), electronics (phones/consoles/laptops), and general marketplace
items - instead of hard-coding used-car assumptions everywhere.
"""

from dataclasses import dataclass, field


# Common Haraj section tags users can pick from in the UI or CLI.
HARAJ_SECTION_TAGS = {
    "All of Haraj (no filter)": None,
    "Cars · حراج السيارات": "حراج السيارات",
    "All Electronics · حراج الأجهزة": "حراج الأجهزة",
    "Computer Parts / GPUs · ملحقات كمبيوتر": "ملحقات كمبيوتر",
    "Computers · أجهزة كمبيوتر": "أجهزة كمبيوتر",
    "Desktop PCs · كمبيوتر مكتبي": "كمبيوتر مكتبي",
    "Phones · جوالات": "جوالات",
    "iPhone · ايفون iPhone": "ايفون iPhone",
    "PlayStation · اجهزة بلاي ستيشن PS": "اجهزة بلاي ستيشن PS",
    "TVs & Audio · تلفزيونات وصوتيات": "تلفزيونات وصوتيات",
}


@dataclass(frozen=True)
class CategoryProfile:
    key: str
    label: str
    icon: str
    item_noun: str
    item_noun_plural: str
    default_tag: str | None
    min_price: int
    max_price: int
    bare_means_thousands: bool
    uses_year_mileage: bool
    exclude_bundles_default: bool
    good_deal_discount: float
    strong_deal_discount: float
    overpriced_margin: float
    implausible_discount: float
    placeholder_query: str
    placeholder_filter: str
    placeholder_budget_min: str
    placeholder_budget_max: str
    red_flags: list = field(default_factory=list)
    positive_signals: list = field(default_factory=list)
    parts_tags: list = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Red flags & positive signals per domain
# --------------------------------------------------------------------------- #

CAR_RED_FLAGS = [
    ("major", "salvage / for parts (تشليح)", ["تشليح", "تشلييح", "شليح", "مشلح", "تشليحه", "للتشليح"]),
    ("major", "fire damage (محروق)", ["محروق", "محروقه", "محترق", "محترقه", "احترق", "احترقت"]),
    ("major", "total loss (خسارة كلية / تالف)", ["خساره كليه", "تالف", "تالفه", "تلفان", "هيكل تالف"]),
    ("major", "flood damage (غرق)", ["غرق", "غريق", "غرقان", "غرقانه", "دخله ماء", "دخل عليه ماء", "دخلها ماء"]),
    ("major", "heavy crash (مصدوم / حادث قوي)", ["مصدوم", "مصدومه", "حادث قوي", "صدمه قويه", "مهشم", "مهشمه", "مقلوب", "مقلوبه"]),
    ("major", "engine problem (مكينة)", [
        "مكينه ضعيفه", "خبطه مكينه", "محتاج مكينه", "تحتاج مكينه",
        "مكينه تعبانه", "مكينه خربانه", "مكينه عطلانه", "مكينه فيها مشكله",
        "مشكله بالمكينه", "مشكله في المكينه",
    ]),
    ("major", "transmission problem (قير)", [
        "القير ضعيف", "قير ضعيف", "قير تعبان", "مشكله بالقير", "مشكله في القير",
        "قير خربان", "محتاج قير", "القير يفصل", "قير فيه مشكله", "قير فيه نتعه", "القير ينتع",
    ]),
    ("moderate", "repainted (رش / صبغ)", [
        "رش", "رشه", "رشوش", "رشو", "رشات", "مرشوش", "مرشوشه",
        "صبغ", "مصبوغ", "مصبوغه", "دهان",
    ]),
    ("moderate", "minor accident (حادث / خبطة)", [
        "حادث", "حوادث", "خبطه", "خبطات", "مخبطه", "مخبوط", "مخبوطه", "ضربه", "ضربات", "صدمه",
    ]),
    ("moderate", "needs maintenance (يحتاج صيانة)", [
        "يحتاج صيانه", "محتاج صيانه", "تحتاج صيانه", "فيه ملاحظات", "فيها ملاحظات",
    ]),
    ("moderate", "high scratches / worn (شطب)", ["شطب", "شطوب", "خدوش كثيره", "مستهلك", "مستهلكه"]),
]

CAR_POSITIVES = [
    ("agency / like-new (وكالة)", ["وكاله", "بحاله الوكاله"]),
    ("clean (نظيف)", ["نظيف", "نظيفه", "نظيفه جدا"]),
    ("no accidents (بدون حوادث)", ["بدون حوادث", "ماعليه حوادث", "خاليه من الحوادث"]),
    ("inspection welcome (شرط الفحص)", ["شرط الفحص", "فحص كامل", "فحص نظيف", "يقبل الفحص"]),
    ("warranty (ضمان)", ["تحت الضمان", "ضمان الوكاله", "فيه ضمان"]),
    ("single owner / personal use (استخدام شخصي)", ["استخدام شخصي", "المالك الاول", "first owner"]),
]

GPU_RED_FLAGS = [
    ("major", "for parts / broken (للقطع / عطلان)", [
        "للقطع", "قطع غيار", "للتشليح", "تشليح", "عطلان", "عطلانه", "خربان", "خربانه",
        "تالف", "تالفه", "لا يعمل", "ما يشتغل", "مايشتغل", "لا يشتغل", "ميت", "مضروب",
        "للصيانه", "للصيانة", "يحتاج صيانه", "محتاج صيانه", "تحتاج صيانه", "لا يعطي صوره",
        "ما يعطي صوره", "شاشه سوداء", "for parts", "not working", "broken", "dead", "faulty",
    ]),
    ("major", "artifacting / VRAM / chip fault (تقطيع / شيب)", [
        "ارتيفاكت", "artifacts", "artifact", "خطوط بالشاشه", "خطوط في الشاشه",
        "مشكله في الشيب", "الشيب مضروب", "مشكله في الرام", "حرق", "محروق", "محروقه",
    ]),
    ("major", "heavy damage / broken fans (مكسور / معوج)", [
        "مكسور", "مكسوره", "مراوح مكسوره", "المراوح مكسوره", "معوج", "معوجه",
        "مكسور المروحه", "بدون مراوح", "الريش غير موجوده",
    ]),
    ("moderate", "used for mining (تعدين)", [
        "تعدين", "للتعدين", "mining", "mined", "معدن عليه", "كان للتعدين",
    ]),
    ("moderate", "opened / repasted (مفكوك)", [
        "مفكوك", "مفكوكه", "انفك", "تم فكه", "تغيير معجون", "معجون حراري", "repasted", "opened",
    ]),
    ("moderate", "high temps / coil whine (حرارة / صوت)", [
        "حراره عاليه", "يسخن", "حرارته عاليه", "صوت مروحه", "مروحه فيها صوت",
        "كويل واين", "coil whine", "overheating",
    ]),
    ("moderate", "no box / cosmetic wear (بدون كرتون / خدوش)", [
        "بدون كرتون", "ما معه كرتون", "بدون اغراض", "خدوش", "مخوش",
    ]),
]

GPU_POSITIVES = [
    ("sealed / brand new (جديد مختم)", ["جديد", "مختم", "مقفل", "بتغليف المصنع", "sealed", "brand new"]),
    ("under warranty (تحت الضمان)", ["تحت الضمان", "ضمان", "بضمانه", "فاتوره", "الفاتوره", "warranty"]),
    ("clean / tested (نظيف على الشرط)", ["نظيف", "نظيفه", "على الشرط", "علي الشرط", "شرط الفحص", "شغال 100", "بأعلى كفاءه"]),
    ("light use / gaming only (استخدام خفيف)", ["استخدام خفيف", "استعمال خفيف", "قيمنق فقط", "استخدام شخصي", "نادر الاستخدام"]),
    ("original box included (مع الكرتون)", ["مع الكرتون", "بكامل اغراضه", "بكامل ملحقاته", "مع كرتونه", "بالكرتون"]),
    ("never opened (غير مفكوك)", ["غير مفكوك", "ما انفك", "بختم الوكاله", "بختم المصنع"]),
]

ELECTRONICS_RED_FLAGS = [
    ("major", "for parts / broken (للقطع / عطلان)", [
        "للقطع", "قطع غيار", "تشليح", "عطلان", "عطلانه", "خربان", "خربانه",
        "تالف", "تالفه", "لا يعمل", "ما يشتغل", "مايشتغل", "مضروب",
        "للصيانه", "يحتاج صيانه", "محتاج صيانه", "تحتاج صيانه",
        "for parts", "not working", "broken", "dead", "faulty",
    ]),
    ("major", "iCloud / account / MDM locked (اي كلاود / محظور)", [
        "اي كلاود", "ايكلاود", "icloud", "مقفل برقم سري", "محظور", "باند", "banned", "mdm", "مقفل شبكه",
    ]),
    ("major", "cracked screen / display defect (شاشة مكسورة / خط)", [
        "شاشه مكسوره", "الشاشه مكسوره", "كسر بالشاشه", "كسر في الشاشه", "كسر شاشه",
        "خط اخضر", "خطوط بالشاشه", "بقعه سوداء", "حرق شاشه", "تطبيع", "burn in",
        "اللمس لا يعمل", "تاتش لا يعمل", "شاشه تجاريه",
    ]),
    ("major", "water damage / FaceID broken (ماء / فيس ايدي)", [
        "دخل عليه ماء", "دخله ماء", "طاح في الماء", "فيس ايدي لا يعمل", "face id لا يعمل",
        "البصمه لا تعمل", "مكسور", "مكسوره",
    ]),
    ("moderate", "refurbished / replaced parts (مجدد / مغير)", [
        "مجدد", "مجدده", "refurbished", "مغير شاشه", "مغير بطاريه", "شاشه مغيره",
        "بطاريه مغيره", "مفكوك", "تم اصلاحه", "مصلح",
    ]),
    ("moderate", "cosmetic wear / scratches (خدوش / دقات)", [
        "خدوش", "مخوش", "دقه", "دقات", "طقات", "شطب", "شطوب", "مستهلك", "مستهلكه",
    ]),
    ("moderate", "no box / accessories (بدون كرتون)", [
        "بدون كرتون", "بدون اغراض", "بدون شاحن", "بدون يد", "بدون كنترولر",
    ]),
]

ELECTRONICS_POSITIVES = [
    ("sealed / brand new (جديد مختم)", ["جديد", "مختم", "مقفل", "بتغليف المصنع", "sealed", "brand new"]),
    ("under warranty (تحت الضمان)", ["تحت الضمان", "ضمان", "ضمان حاسبات العرب", "فاتوره", "warranty"]),
    ("clean / mint (نظيف / أخو الجديد)", ["نظيف", "نظيفه", "اخو الجديد", "شبه جديد", "كالجديد", "على الشرط", "شرط الفحص"]),
    ("original box included (بكامل أغراضه)", ["مع الكرتون", "بكامل اغراضه", "بكامل ملحقاته", "بالكرتون"]),
    ("never opened (غير مفكوك)", ["غير مفكوك", "ما انفك", "بدون فك", "وكاله"]),
]

GENERAL_RED_FLAGS = [
    ("major", "for parts / broken (للقطع / عطلان)", [
        "للقطع", "قطع غيار", "تشليح", "عطلان", "عطلانه", "خربان", "خربانه",
        "تالف", "تالفه", "لا يعمل", "ما يشتغل", "مايشتغل", "مكسور", "مكسوره",
        "للصيانه", "يحتاج صيانه", "محتاج صيانه", "تحتاج صيانه",
        "for parts", "not working", "broken", "damaged", "faulty",
    ]),
    ("moderate", "refurbished / repaired (مصلح / مجدد)", [
        "مجدد", "مصلح", "تم اصلاحه", "مفكوك", "فيه ملاحظات", "فيها ملاحظات", "عيب بسيط",
    ]),
    ("moderate", "worn / scratches (خدوش / مستهلك)", [
        "خدوش", "مخوش", "شطب", "شطوب", "مستهلك", "مستهلكه", "قديم",
    ]),
]

GENERAL_POSITIVES = [
    ("brand new / sealed (جديد)", ["جديد", "جديده", "مختم", "مقفل", "sealed", "brand new"]),
    ("clean / like new (نظيف / شبه جديد)", ["نظيف", "نظيفه", "اخو الجديد", "شبه جديد", "على الشرط", "شرط الفحص"]),
    ("warranty / receipt (ضمان / فاتورة)", ["تحت الضمان", "ضمان", "فاتوره", "warranty"]),
    ("complete / original box (بكامل أغراضه)", ["مع الكرتون", "بكامل اغراضه", "بكامل ملحقاته"]),
]


# --------------------------------------------------------------------------- #
# Profiles registry
# --------------------------------------------------------------------------- #

CATEGORIES: dict[str, CategoryProfile] = {
    "cars": CategoryProfile(
        key="cars",
        label="Cars · حراج السيارات",
        icon="🚗",
        item_noun="car",
        item_noun_plural="cars",
        default_tag="حراج السيارات",
        min_price=3_000,
        max_price=5_000_000,
        bare_means_thousands=True,
        uses_year_mileage=True,
        exclude_bundles_default=False,
        good_deal_discount=12.0,
        strong_deal_discount=20.0,
        overpriced_margin=8.0,
        implausible_discount=60.0,
        placeholder_query="e.g. باجيرو or كامري",
        placeholder_filter="e.g. ربع · GLS · فل كامل · سعودي · manual",
        placeholder_budget_min="e.g. 20000 or 20k",
        placeholder_budget_max="e.g. 30000 or 30k",
        red_flags=CAR_RED_FLAGS,
        positive_signals=CAR_POSITIVES,
        parts_tags=["قطع غيار", "ملحقات", "تشليح"],
    ),
    "gpus": CategoryProfile(
        key="gpus",
        label="Graphics Cards · كروت شاشة",
        icon="🎮",
        item_noun="GPU",
        item_noun_plural="GPUs",
        default_tag="ملحقات كمبيوتر",
        min_price=150,
        max_price=25_000,
        bare_means_thousands=False,
        uses_year_mileage=False,
        exclude_bundles_default=True,
        good_deal_discount=12.0,
        strong_deal_discount=22.0,
        overpriced_margin=10.0,
        implausible_discount=60.0,
        placeholder_query="e.g. RTX 4070 or RX 7800 XT",
        placeholder_filter="e.g. 4070 Ti · ASUS · 16GB · ضمان · جديد",
        placeholder_budget_min="e.g. 1500",
        placeholder_budget_max="e.g. 2500",
        red_flags=GPU_RED_FLAGS,
        positive_signals=GPU_POSITIVES,
        parts_tags=["تشليح"],  # NEVER flag ملحقات كمبيوتر as parts!
    ),
    "electronics": CategoryProfile(
        key="electronics",
        label="Phones, Consoles & Tech · حراج الأجهزة",
        icon="📱",
        item_noun="item",
        item_noun_plural="items",
        default_tag="حراج الأجهزة",
        min_price=50,
        max_price=100_000,
        bare_means_thousands=False,
        uses_year_mileage=False,
        exclude_bundles_default=False,
        good_deal_discount=12.0,
        strong_deal_discount=22.0,
        overpriced_margin=10.0,
        implausible_discount=60.0,
        placeholder_query="e.g. ايفون 15 برو or بلايستيشن 5",
        placeholder_filter="e.g. 256GB · Pro · Slim · ضمان · جديد",
        placeholder_budget_min="e.g. 1000",
        placeholder_budget_max="e.g. 3000",
        red_flags=ELECTRONICS_RED_FLAGS,
        positive_signals=ELECTRONICS_POSITIVES,
        parts_tags=["قطع غيار", "تشليح"],
    ),
    "general": CategoryProfile(
        key="general",
        label="Anything on Haraj · كل حراج",
        icon="🛍️",
        item_noun="listing",
        item_noun_plural="listings",
        default_tag=None,
        min_price=20,
        max_price=5_000_000,
        bare_means_thousands=False,
        uses_year_mileage=False,
        exclude_bundles_default=False,
        good_deal_discount=15.0,
        strong_deal_discount=25.0,
        overpriced_margin=12.0,
        implausible_discount=65.0,
        placeholder_query="e.g. كاميرا سوني, ساعة ابل, دراجة, مكيف...",
        placeholder_filter="e.g. جديد · ضمان · نظيف",
        placeholder_budget_min="e.g. 200",
        placeholder_budget_max="e.g. 2000",
        red_flags=GENERAL_RED_FLAGS,
        positive_signals=GENERAL_POSITIVES,
        parts_tags=["قطع غيار", "تشليح"],
    ),
}


def get_category(key: str | None) -> CategoryProfile:
    """Return the CategoryProfile for `key`, defaulting to 'cars'."""
    return CATEGORIES.get((key or "cars").lower(), CATEGORIES["cars"])
