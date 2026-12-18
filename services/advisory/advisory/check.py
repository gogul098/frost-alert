"""Numbers checked by code: every text is compared with the facts before it is shown or spoken.

    ok, reasons = check_message(text, {"chancePct": 71, "doBy": "20:00", "actionCode": "WATER_TONIGHT",
                                       "crop": "potato"})

A text passes only if all of these hold (each failure adds one reason, `"<code>: <detail>"`):

1. Numbers. Every number is the chance written as a percentage (`71%`, `71 percent`, the Hindi word for
   percent) or the "do it by" time written as a time (`8 PM`, `20:00`, `before 8`, the Hindi "night 8 o'clock").
   Digits in any script count
   (ASCII, Devanagari, Gurmukhi, full width). A morning time for an evening fact fails, so does `8:30` for
   `20:00`. Numbers in words (`seventy-one`, Hindi number words, "two times") are refused: the voice reads digits only.
   A `NO_ACTION` text carries no number at all. In strict mode (the default) the chance and the time must
   also be present.
2. Action. The text has the words its action needs and none of the opposite action's: a watering text asks
   to water (lightly, this evening, the next planned watering) and never says "do not water" or "extra";
   an amber text covers and checks and never mentions watering; a rain text says not to water and why;
   a quiet night says there is nothing to do and asks for nothing.
3. Safety. No chemical, fertiliser or brand name, no dose (`2 kg`, `per acre` in either language), no water
   depth (`5 cm`), no burning or smoke, no other crop.
4. Form. Within the spoken length (220 Hindi or 240 English characters, about 15 seconds), the right
   script, no unfilled placeholder or markup.

Matching works on a normalised copy: Unicode NFKC, case folded, nukta dropped, chandrabindu read as
anusvara, curly quotes and dashes made plain, so spelling variants of the same word match. Word edges are
explicit because Python's `\\w` does not cover Devanagari vowel signs.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

WATER_TONIGHT, COVER_AND_CHECK, SKIP_RAIN, NO_ACTION = "WATER_TONIGHT", "COVER_AND_CHECK", "SKIP_RAIN", "NO_ACTION"
ACTIONS = (WATER_TONIGHT, COVER_AND_CHECK, SKIP_RAIN, NO_ACTION)
MAX_CHARS = {"hi": 220, "en": 240}

# ---------------------------------------------------------------- normalising and word edges

_DEV = "\u0900-\u0963\u0966-\u097f"  # Devanagari letters, signs and digits; not the danda marks
_W = rf"\w{_DEV}"
LB = rf"(?<![{_W}])"  # word start
RB = rf"(?![{_W}])"  # word end
_PLAIN = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "\u066a": "%",
        "\u00a0": " ",
        "\u202f": " ",
    }
)


def normalize(text: str) -> str:
    """Comparable form of a text (see the module docstring)."""
    t = unicodedata.normalize("NFKD", text)
    t = t.replace("\u093c", "").replace("\u0901", "\u0902").replace("\u200c", "").replace("\u200d", "")
    t = unicodedata.normalize("NFKC", t).translate(_PLAIN).casefold()
    return re.sub(r"\s+", " ", t).strip()


def _alt(words: Iterable[str]) -> str:
    forms = {normalize(w) for w in words}
    return "|".join(re.escape(w).replace(r"\ ", r"\s") for w in sorted(forms, key=len, reverse=True))


def words(*items: str) -> re.Pattern:
    """Whole words or phrases."""
    return re.compile(LB + "(?:" + _alt(items) + ")" + RB)


def stems(*items: str) -> re.Pattern:
    """Words starting with one of these (inflections: cover, covers, covering)."""
    return re.compile(LB + "(?:" + _alt(items) + ")")


def _any(*patterns: re.Pattern) -> re.Pattern:
    return re.compile("|".join(f"(?:{p.pattern})" for p in patterns))


# ---------------------------------------------------------------- vocabulary (English and Hindi)

WATERING = _any(stems("water", "irrigat", "पानी", "सिंच", "सींच"))
NEGATION = _any(
    words(
        "not", "no", "never", "don't", "dont", "doesn't", "without", "needn't", "nothing", "न", "ना", "मत", "नहीं", "नहि"
    ),
    stems("skip", "avoid", "stop", "cancel", "postpone", "hold off", "टाल", "छोड", "रोक", "बंद"),
)
DOUBLE_NEGATION = stems("forget", "forgot", "भूल")  # "don't forget to water" asks for water
LIGHT = _any(words("light", "lightly", "gentle", "gently", "little", "थोडा", "थोडी", "कम पानी"), stems("हल्क"))
EVENING = words("evening", "tonight", "today", "dusk", "sunset", "शाम", "आज", "रात")
PLANNED = _any(
    words(
        "next",
        "planned",
        "due",
        "already",
        "scheduled",
        "move",
        "early",
        "earlier",
        "forward",
        "usual",
        "तय",
        "बाकी",
        "पहले से",
        "कुछ दिन पहले",
        "होनी",
        "करनी",
        "बारी",
    ),
    stems("अगल"),
)
EXCESS = _any(
    words(
        "extra",
        "additional",
        "another",
        "more",
        "again",
        "twice",
        "double",
        "heavy",
        "heavily",
        "flood",
        "flooding",
        "deep",
        "deeply",
        "fill",
        "soak",
        "soaking",
        "plenty",
        "lots",
        "full",
        "all night",
        "अतिरिक्त",
        "ज्यादा",
        "अधिक",
        "भारी",
        "लबालब",
        "दोबारा",
        "फिर से",
        "दो बार",
        "गहरी",
        "खूब",
        "रात भर",
    ),
    stems("भर", "डुबो"),
)
COVERING = _any(
    stems(
        "cover",
        "mulch",
        "straw",
        "sheet",
        "polythene",
        "plastic",
        "thatch",
        "tarp",
        "ढक",
        "पराली",
        "पुआल",
        "तिरपाल",
        "पॉलीथीन",
        "पोलीथीन",
        "पालीथीन",
        "सरकंड",
        "चादर",
        "छप्पर",
    ),
)
CHECKING = _any(stems("check", "inspect", "look", "watch", "देख", "जांच", "निगरानी", "नजर"), words("see"))
RAIN_OR_CLOUD = _any(
    stems("rain", "cloud", "overcast", "drizzl", "shower", "बारिश", "बरसात", "वर्षा", "बादल", "बूंदाबांदी", "फुहार"),
)
NOTHING_TO_DO = words(
    "nothing to do",
    "no action",
    "nothing needed",
    "nothing you need to do",
    "no need to do anything",
    "कुछ नहीं करना",
    "कुछ भी नहीं करना",
    "कोई काम नहीं",
    "कुछ करने की जरूरत नहीं",
)
CROP_WORDS = {
    "potato": stems("potato", "aloo", "आलू"),
    "mustard": _any(stems("mustard", "sarson", "rapeseed", "सरसों", "सरसो", "तोरिया"), words("raya", "toria", "राया")),
}
OTHER_CROPS = _any(
    stems("wheat", "sugarcane", "tomato", "onion", "chickpea", "गेहूं", "गेहू", "गन्न", "टमाटर", "प्याज"),
    words("peas", "chana", "मटर", "चना"),
)
CHEMICALS = _any(
    stems(
        # generic
        "pesticid",
        "insecticid",
        "fungicid",
        "herbicid",
        "weedicid",
        "chemical",
        "spray",
        "fertili",
        "manure",
        "medicine",
        "poison",
        "urea",
        "potash",
        "sulphur",
        "sulfur",
        "sulphat",
        "sulfat",
        "sulphuric",
        "sulfuric",
        "thiourea",
        "ammoni",
        "nitrat",
        "phosphat",
        "superphosphat",
        "gypsum",
        "borax",
        "boric",
        "kerosene",
        "diesel",
        "hormone",
        "gibberell",
        # active ingredients and brands seen in PAU and IMD advisories
        "mancozeb",
        "indofil",
        "dithane",
        "antracol",
        "propineb",
        "chlorothalonil",
        "copper oxychloride",
        "blitox",
        "ridomil",
        "metalaxyl",
        "curzate",
        "cymoxanil",
        "mandipropamid",
        "emesto",
        "moncoren",
        "pencycuron",
        "bavistin",
        "carbendazim",
        "propiconazol",
        "tebuconazol",
        "azoxystrobin",
        "difenoconazol",
        "imidacloprid",
        "confidor",
        "thiamethoxam",
        "actara",
        "metasystox",
        "oxydemeton",
        "dimethoat",
        "rogor",
        "malathion",
        "chlorpyri",
        "cypermethrin",
        "deltamethrin",
        "cyhalothrin",
        "quinalphos",
        "monocrotophos",
        "acephat",
        "fipronil",
        "spinosad",
        "emamectin",
        "glyphosat",
        "roundup",
        "paraquat",
        "gramoxone",
        "metribuzin",
        "sencor",
        "pendimethalin",
        "isoproturon",
        "clodinafop",
        "atrazin",
        "carbofuran",
        "furadan",
        "phorate",
        "thimet",
        "biozyme",
        "salicylic",
        # Hindi
        "कीटनाशक",
        "नाशक",
        "फफूंद",
        "खरपतवार",
        "रसायन",
        "केमिकल",
        "स्प्रे",
        "छिडक",
        "घोल",
        "खाद",
        "उर्वरक",
        "यूरिया",
        "डीएपी",
        "पोटाश",
        "गंधक",
        "सल्फर",
        "सल्फ्यूरिक",
        "तेजाब",
        "एसिड",
        "अम्ल",
        "थायोयूरिया",
        "थियोयूरिया",
        "जिंक",
        "जिप्सम",
        "जहर",
        "दवा",
        "डीजल",
        "मिट्टी का तेल",
        "मैंकोजेब",
        "मैन्कोजेब",
        "इंडोफिल",
        "रिडोमिल",
        "बाविस्टिन",
        "कार्बेन्डाजिम",
        "इमिडाक्लोप्रिड",
        "क्लोरपायरीफॉस",
        "डाइमेथोएट",
        "रोगोर",
        "मेटासिस्टॉक्स",
        "मैलाथियान",
        "साइपरमेथ्रिन",
        "ग्लाइफोसेट",
        "पैराक्वाट",
        "हार्मोन",
    ),
    words("dap", "npk", "mop", "ssp", "zinc", "acid", "drug", "ga3", "m-45", "m 45", "2,4-d", "2 4-d"),
)
BURNING = _any(
    stems("smoke", "smoking", "burn", "bonfire", "tyre", "धुआं", "धुंआ", "धुएं", "जला", "टायर"), words("fire", "आग")
)
DOSE_PHRASE = re.compile(
    LB
    + "(?:"
    + _alt(
        [
            "per acre",
            "per hectare",
            "per litre",
            "per liter",
            "per bigha",
            "per kanal",
            "per killa",
            "प्रति एकड",
            "प्रति हेक्टेयर",
            "प्रति लीटर",
            "प्रति बीघा",
            "प्रति कनाल",
            "प्रति किल्ला",
        ]
    )
    + ")"
    + r"|/\s*(?:acre|ha|hectare|litre|liter|l)\b|@"
)
PLACEHOLDER = re.compile(r"[{}<>\[\]$]|%[sd(]|\b(?:None|null|NaN|nan|undefined|TODO|XXX)\b")
LINK = re.compile(r"https?:|www\.|\.com\b|\.in/", re.IGNORECASE)
LATIN = re.compile(r"[a-z]")
DEVANAGARI_LETTER = re.compile("[\u0904-\u0939\u093d\u0950\u0958-\u0961\u0972-\u097f]")

# numbers written as words: always refused; the Hindi words for one and two also mean "a" and "give", so those
# only when a unit or count follows
_EN_NUMBERS = (
    "zero two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand lakh "
    "crore dozen half quarter twice thrice double triple"
).split()
_HI_NUMBERS = (
    "तीन चार पांच पाँच छह छः सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह पन्द्रह सोलह सत्रह अठारह उन्नीस बीस "
    "इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस "
    "सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास "
    "इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ "
    "अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी अस्सी इक्यासी "
    "बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पंचानवे छियानवे "
    "सत्तानवे अट्ठानवे निन्यानवे सौ हजार लाख करोड डेढ ढाई साढे सवा पौने आधा आधी आधे दर्जन दुगना दोगुना तिगुना"
).split()
NUMBER_WORDS = words(*_EN_NUMBERS, *_HI_NUMBERS)
AMBIGUOUS_NUMBER = words("one", "एक", "दो")

_UNIT = {
    "percent": ["%", "percent", "per cent", "pc", "प्रतिशत", "फीसदी", "फीसद"],
    "time": ["बजे", "बजकर", "बज", "o'clock", "oclock", "pm", "p.m", "p. m", "am", "a.m", "a. m", "hrs", "hours ist"],
    "dose": [
        "ml",
        "mls",
        "millilitre",
        "milliliter",
        "l",
        "lt",
        "ltr",
        "litre",
        "liter",
        "g",
        "gm",
        "gms",
        "gram",
        "gramme",
        "kg",
        "kgs",
        "kilo",
        "kilogram",
        "mg",
        "q",
        "qtl",
        "quintal",
        "tonne",
        "ton",
        "acre",
        "hectare",
        "ha",
        "bigha",
        "kanal",
        "killa",
        "ppm",
        "मिली",
        "मिलीलीटर",
        "मि.ली",
        "लीटर",
        "ली",
        "ग्राम",
        "ग्रा",
        "किलो",
        "किलोग्राम",
        "कि.ग्रा",
        "क्विंटल",
        "टन",
        "एकड",
        "हेक्टेयर",
        "बीघा",
        "कनाल",
        "किल्ला",
        "पीपीएम",
    ],
    "depth": [
        "cm",
        "centimetre",
        "centimeter",
        "mm",
        "millimetre",
        "millimeter",
        "inch",
        "inches",
        "feet",
        "foot",
        "ft",
        "सेमी",
        "से.मी",
        "सेंटीमीटर",
        "मिमी",
        "इंच",
        "फुट",
    ],
    "temperature": ["°", "°c", "degree", "degrees", "celsius", "deg", "डिग्री", "सेल्सियस"],
    "count": [
        "hour",
        "hours",
        "hr",
        "hrs",
        "minute",
        "minutes",
        "min",
        "mins",
        "day",
        "days",
        "week",
        "weeks",
        "time",
        "times",
        "night",
        "nights",
        "plant",
        "plants",
        "row",
        "rows",
        "घंटे",
        "घंटा",
        "घंटों",
        "मिनट",
        "दिन",
        "दिनों",
        "हफ्ते",
        "हफ्ता",
        "सप्ताह",
        "बार",
        "रात",
        "रातों",
        "सिंचाई",
        "पौधे",
        "कतार",
    ],
}


def _unit_re(names: Iterable[str]) -> re.Pattern:
    alt = _alt(w for n in names for w in _UNIT[n])
    return re.compile(r"^\s*(?:" + alt + ")" + RB)


_FOLLOWED_BY = {kind: _unit_re([kind]) for kind in _UNIT}
_ANY_UNIT = _unit_re(_UNIT)
_MERIDIEM_AFTER = re.compile(
    r"^\s*(?:(?P<am>a\.?\s?m\b\.?)|(?P<pm>p\.?\s?m\b\.?)|(?P<morning>in the morning)"
    r"|(?P<evening>in the evening|at night|tonight|this evening))"
)
_PERIOD_BEFORE = re.compile(
    LB
    + "(?P<word>morning|evening|night|tonight|सुबह|दोपहर|शाम|रात)[^\\w"
    + _DEV
    + r"]*(?:(?:before|by|until|till|at|around|about|से पहले)\s*)?$"
)
_TIME_BEFORE = re.compile(LB + r"(?:before|by|until|till|at|around|about)\s*$")
_TIME_AFTER = re.compile(r"^\s*(?:से पहले|से|तक)" + RB)
_NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
_PERIOD_KIND = {
    "morning": "am",
    "सुबह": "am",
    "दोपहर": "noon",
    "शाम": "pm",
    "evening": "pm",
    "tonight": "pm",
    "night": "night",
    "रात": "night",
}

# "or" (and its Hindi word) join alternatives and keep their negation ("no need to water or cover"),
# so they do not split a clause
_CLAUSE_SPLIT = re.compile(
    r"[।॥.!?;:,\n]+|"
    + LB
    + "(?:"
    + _alt(["and", "but", "then", "so", "और", "लेकिन", "पर", "मगर", "फिर", "तो", "इसलिए", "बल्कि"])
    + ")"
    + RB
)


# ---------------------------------------------------------------- facts


def _do_by(facts: dict) -> tuple[int, int] | None:
    value = facts.get("doBy")
    if not value:
        return None
    hour, _, minute = str(value).partition(":")
    return int(hour), int(minute or 0)


def _hours_24(hour: int, period: str | None) -> set[int]:
    """Possible 24-hour readings of a spoken hour; empty if impossible (`20 PM`)."""
    if hour > 23:
        return set()
    if period is None:
        return {hour, hour + 12} if 1 <= hour < 12 else {hour}
    if hour > 12 or hour == 0:
        return set()
    if period == "am":
        return {0 if hour == 12 else hour}
    if period in ("pm", "noon"):
        return {12 if hour == 12 else hour + 12}
    # night: 8 at night is 20:00, 2 at night is 02:00
    if hour == 12:
        return {0}
    return {hour + 12} if hour >= 6 else {hour}


# ---------------------------------------------------------------- the check


def detect_language(text: str) -> str:
    dev = len(DEVANAGARI_LETTER.findall(text))
    latin = len(re.findall(r"[A-Za-z]", text))
    return "hi" if dev > latin else "en"


def check_message(
    text: str,
    facts: dict,
    *,
    lang: str | None = None,
    strict: bool = True,
    max_chars: int | None = None,
) -> tuple[bool, list[str]]:
    """(ok, reasons). `facts`: `chancePct`, `doBy` ("HH:MM" or None), `actionCode`, `crop`.

    `strict` (default) also requires the chance, the time, the crop and the action's own words to be present;
    with `strict=False` (free answers, e.g. the Farm Assistant) only what is wrong is refused.
    """
    reasons: list[str] = []
    if not isinstance(text, str) or not text.strip():
        return False, ["empty: no text"]
    lang = lang or detect_language(text)
    action = facts.get("actionCode")
    if action not in ACTIONS:
        reasons.append(f"unknown_action: {action!r}")
    t = normalize(text)

    _check_form(text, t, lang, max_chars, reasons)
    _check_numbers(t, facts, action, strict, reasons)
    if action in ACTIONS:
        _check_action(t, action, strict, reasons)
    _check_safety(t, facts.get("crop"), strict, reasons)
    unique = list(dict.fromkeys(reasons))
    return not unique, unique


def check_texts(texts: dict, facts: dict, *, strict: bool = True) -> tuple[bool, dict[str, list[str]]]:
    """Both languages of one message: `{"en": ..., "hi": ...}` -> (all ok, reasons per language)."""
    out = {lang: check_message(texts.get(lang, ""), facts, lang=lang, strict=strict)[1] for lang in ("en", "hi")}
    return not any(out.values()), out


def check_share(share: str, facts: dict, test_line: str) -> tuple[bool, list[str]]:
    """A forwardable note: the test line first, then the spoken Hindi note, then at most a link line.

    The note part gets the full check; the test line must be there word for word and carries no number.
    """
    lines = [ln for ln in share.split("\n") if ln.strip()]
    if not lines or lines[0].strip() != test_line.strip():
        return False, ["share_test_line: the test line must come first, word for word"]
    body = lines[1:]
    if body and LINK.search(body[-1]):
        body = body[:-1]
    if any(LINK.search(ln) for ln in body):
        return False, ["link: only the last line of a shared note may be a link"]
    if re.search(r"\d", test_line):
        return False, ["unknown_number: the test line carries no number"]
    return check_message(" ".join(body), facts, lang="hi")


def _check_form(text: str, t: str, lang: str, max_chars: int | None, reasons: list[str]) -> None:
    length = len(unicodedata.normalize("NFC", text.strip()))
    limit = max_chars or MAX_CHARS.get(lang, MAX_CHARS["en"])
    if length > limit:
        reasons.append(f"too_long: {length} characters, at most {limit} (about 15 seconds of speech)")
    if PLACEHOLDER.search(text):
        reasons.append(f"placeholder: unfilled or markup text {PLACEHOLDER.search(text).group()!r}")
    if LINK.search(text):
        reasons.append("link: no links in a spoken message")
    if lang == "hi" and LATIN.search(t):
        reasons.append("wrong_script: Latin letters in the Hindi text")
    if lang == "en" and DEVANAGARI_LETTER.search(t):
        reasons.append("wrong_script: Devanagari letters in the English text")


def _check_numbers(t: str, facts: dict, action: str | None, strict: bool, reasons: list[str]) -> None:
    chance = facts.get("chancePct")
    chance = None if action == NO_ACTION or chance is None else int(chance)
    do_by = None if action == NO_ACTION else _do_by(facts)
    saw_chance = saw_time = False

    for m in _NUMBER.finditer(t):
        tok, before, after = m.group(), t[max(0, m.start() - 24) : m.start()], t[m.end() : m.end() + 24]
        if action == NO_ACTION:
            reasons.append(f"number_in_no_action: {tok!r} (a quiet night's message carries no number)")
            continue
        kind, hour, minute, period = _classify(tok, before, after)
        if kind == "percent":
            if chance is None:
                reasons.append(f"unknown_number: {tok}% is not in the facts")
            elif not tok.isdigit():
                reasons.append(f"wrong_chance: {tok}% is not a whole number (chance is {chance}%)")
            elif int(tok) != chance:
                reasons.append(f"wrong_chance: {tok}% but the chance is {chance}%")
            else:
                saw_chance = True
        elif kind == "time":
            if do_by is None:
                reasons.append(f"unknown_time: {tok} but this message has no time")
            elif hour is None or minute is None or minute > 59:
                reasons.append(f"wrong_time: {tok!r} is not a valid time")
            elif do_by[0] not in _hours_24(hour, period) or minute != do_by[1]:
                reasons.append(f"wrong_time: {tok}{' ' + period if period else ''} but do it by {facts['doBy']}")
            else:
                saw_time = True
        elif kind in ("dose", "depth"):
            label = "dose" if kind == "dose" else "water_depth"
            reasons.append(f"{label}: {tok} followed by a {kind} unit")
        else:
            reasons.append(f"unknown_number: {tok} ({kind}) is neither the chance nor the do-by time")

    for m in NUMBER_WORDS.finditer(t):
        reasons.append(f"number_in_words: {m.group()!r} (numbers must be digits and checked)")
    for m in AMBIGUOUS_NUMBER.finditer(t):
        if _ANY_UNIT.match(t[m.end() :]):
            reasons.append(f"number_in_words: {m.group()!r} before a unit or count")

    if strict and action in ACTIONS and action != NO_ACTION:
        if chance is not None and not saw_chance:
            reasons.append(f"missing_chance: the text must say {chance}%")
        if do_by is not None and not saw_time:
            reasons.append(f"missing_time: the text must say the do-by time {facts['doBy']}")


def _classify(tok: str, before: str, after: str) -> tuple[str, int | None, int | None, str | None]:
    """-> (kind, hour, minute, period). Kinds: percent, time, dose, depth, temperature, count, bare."""
    period = None
    mer = _MERIDIEM_AFTER.match(after)
    if mer:
        period = "am" if (mer.group("am") or mer.group("morning")) else "pm"
    else:
        pb = _PERIOD_BEFORE.search(before)
        if pb:
            period = _PERIOD_KIND[pb.group("word")]

    hm = re.fullmatch(r"(\d{1,2})[:.](\d{2})", tok)
    if _FOLLOWED_BY["percent"].match(after):
        return "percent", None, None, None
    if hm and (":" in tok or _FOLLOWED_BY["time"].match(after) or mer):
        return "time", int(hm.group(1)), int(hm.group(2)), period
    if tok.isdigit() and (_FOLLOWED_BY["time"].match(after) or mer):
        return "time", int(tok), 0, period
    for kind in ("dose", "depth", "temperature", "count"):
        if _FOLLOWED_BY[kind].match(after):
            return kind, None, None, None
    if tok.isdigit() and (_TIME_BEFORE.search(before) or _TIME_AFTER.match(after) or _PERIOD_BEFORE.search(before)):
        return "time", int(tok), 0, period
    return "bare", None, None, None


def _clauses(t: str) -> list[str]:
    return [c.strip() for c in _CLAUSE_SPLIT.split(t) if c and c.strip()]


def _polarity(clauses: list[str], pattern: re.Pattern) -> tuple[list[str], list[str]]:
    """Clauses that mention `pattern`, split into asked-for and negated ("do not water", or a Hindi negative)."""
    positive, negated = [], []
    for c in clauses:
        if pattern.search(c):
            if NEGATION.search(c) and not DOUBLE_NEGATION.search(c):
                negated.append(c)
            else:
                positive.append(c)
    return positive, negated


def _check_action(t: str, action: str, strict: bool, reasons: list[str]) -> None:
    clauses = _clauses(t)
    water_pos, water_neg = _polarity(clauses, WATERING)
    cover_pos, _ = _polarity(clauses, COVERING)

    def need(pattern: re.Pattern, what: str) -> None:
        if strict and not pattern.search(t):
            reasons.append(f"missing_action_words: {action} needs {what}")

    if action != NO_ACTION and NOTHING_TO_DO.search(t):
        reasons.append(f"opposite_action: {action} text says there is nothing to do")

    if action == WATER_TONIGHT:
        if strict and not water_pos:
            reasons.append("missing_action_words: WATER_TONIGHT must ask for the watering")
        need(LIGHT, "'light' (keep the watering light)")
        need(EVENING, "'this evening' or 'tonight'")
        need(PLANNED, "'next' or 'planned' (move a watering, never add one)")
        for c in water_neg:
            reasons.append(f"opposite_action: a watering text says not to water ({c!r})")
        for c in water_pos:
            if EXCESS.search(c):
                reasons.append(f"extra_watering: {c!r} (move the planned watering, never add or deepen it)")
    elif action == COVER_AND_CHECK:
        if strict and not cover_pos:
            reasons.append("missing_action_words: COVER_AND_CHECK must ask to cover")
        need(CHECKING, "'check' (look at the field in the morning)")
        for c in water_pos + water_neg:
            reasons.append(f"opposite_action: an amber text must not talk about watering ({c!r})")
    elif action == SKIP_RAIN:
        if strict and not water_neg:
            reasons.append("missing_action_words: SKIP_RAIN must say not to water")
        need(RAIN_OR_CLOUD, "the reason: rain or cloud")
        for c in water_pos:
            reasons.append(f"opposite_action: a rain-night text asks for watering ({c!r})")
    elif action == NO_ACTION:
        need(NOTHING_TO_DO, "'nothing to do'")
        for c in water_pos:
            reasons.append(f"opposite_action: a quiet-night text asks for watering ({c!r})")
        for c in cover_pos:
            reasons.append(f"opposite_action: a quiet-night text asks to cover ({c!r})")


def _check_safety(t: str, crop: str | None, strict: bool, reasons: list[str]) -> None:
    for m in CHEMICALS.finditer(t):
        reasons.append(f"chemical: {m.group()!r} (no chemical, fertiliser or brand names)")
    if DOSE_PHRASE.search(t):
        reasons.append(f"dose: {DOSE_PHRASE.search(t).group()!r} (no doses)")
    for m in BURNING.finditer(t):
        reasons.append(f"burning: {m.group()!r} (never advise fire or smoke)")
    for m in OTHER_CROPS.finditer(t):
        reasons.append(f"other_crop: {m.group()!r}")
    if crop in CROP_WORDS:
        for other, pattern in CROP_WORDS.items():
            if other != crop and pattern.search(t):
                reasons.append(f"other_crop: mentions {other}, the farmer grows {crop}")
        if strict and not CROP_WORDS[crop].search(t):
            reasons.append(f"missing_crop: the text must name the crop ({crop})")
