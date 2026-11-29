"""Turn spoken values into exact ones: rupee amounts, phone numbers and small counts.

Each parser returns ``None`` when it is not sure, so the caller asks again instead of
guessing. Spoken forms cover English, Hindi and romanised Telugu number words.
"""

import re

_EN_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90,
}  # fmt: skip

_HI_UNITS = {
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6,
    "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12,
    "pandrah": 15, "bees": 20, "pachis": 25, "pachees": 25, "tees": 30, "chalis": 40,
    "chaalis": 40, "pachaas": 50, "pachas": 50, "saath": 60, "sattar": 70, "assi": 80,
    "nabbe": 90,
}  # fmt: skip

_TE_UNITS = {
    "okati": 1, "rendu": 2, "moodu": 3, "mudu": 3, "naalugu": 4, "nalugu": 4, "aidu": 5,
    "aaru": 6, "edu": 7, "enimidi": 8, "tommidi": 9, "padi": 10, "padakondu": 11,
    "pannendu": 12, "iravai": 20, "muppai": 30, "nalabhai": 40, "yabhai": 50, "yaabhai": 50,
}  # fmt: skip

NUMBER_WORDS: dict[str, int] = {**_EN_UNITS, **_HI_UNITS, **_TE_UNITS}

_MULTIPLIERS = {
    "k": 1_000, "thousand": 1_000, "hazaar": 1_000, "hazar": 1_000, "hajar": 1_000,
    "hazaar.": 1_000, "veyyi": 1_000, "velu": 1_000, "lakh": 100_000, "lakhs": 100_000,
    "lac": 100_000, "lacs": 100_000, "laksha": 100_000, "crore": 10_000_000,
}  # fmt: skip
_HUNDREDS = {"hundred", "sau", "vandalu", "vanda"}
_CURRENCY = {"rs", "inr", "rupee", "rupees", "rupaye", "rupay", "rupaya", "rupayalu"}
_TIME_WORDS = {
    "month", "months", "mahine", "mahina", "nelalu", "nela", "day", "days", "din",
    "year", "years", "saal", "week", "weeks", "times", "baar",
}  # fmt: skip

_TOKEN = re.compile(r"\d[\d,]*(?:\.\d+)?|[a-z]+")


def _tokens(text: str) -> list[str]:
    lowered = text.lower().replace("₹", " rs ")
    return _TOKEN.findall(lowered)


def _is_numeric(tok: str) -> bool:
    return tok[0].isdigit() or tok in NUMBER_WORDS or tok in _MULTIPLIERS or tok in _HUNDREDS


# Words that change a following number in ways we do not parse ("saadhe teen" = 3.5,
# "one point five"): when one of these precedes a number, we refuse rather than guess.
_UNSURE_MODIFIERS = {
    "point", "saadhe", "sadhe", "saade", "dedh", "dhai", "sava", "paune", "half", "aadha",
    "ara", "mukkal", "pavu", "about_half",
}  # fmt: skip


def _is_year(tok: str) -> bool:
    return tok.isdigit() and len(tok) == 4 and 1900 <= int(tok) <= 2100


def parse_amount(text: str) -> int | None:
    """Parse a rupee amount such as "45,000", "₹45k", "1.5 lakh" or "pachis hazaar".

    The text is split into runs of number-like words, and ambiguous runs are discarded:
    years, phone-like groups ("98765 43210"), counts of time ("three months"), and numbers
    after a modifier we do not parse ("saadhe", "point"). A run with a currency word or a
    multiplier (thousand, hazaar, lakh) wins. Otherwise a plain number of 100 or more is
    accepted only when it is the only candidate left. Anything else returns ``None``, so the
    caller asks again instead of guessing.
    """
    toks = _tokens(text)
    strong: list[int] = []
    plain: list[int] = []
    i = 0
    while i < len(toks):
        if not _is_numeric(toks[i]) or toks[i] in _MULTIPLIERS:
            i += 1
            continue
        start = i
        while i < len(toks) and _is_numeric(toks[i]):
            i += 1
        run = toks[start:i]
        before = toks[start - 1] if start > 0 else ""
        after = toks[i] if i < len(toks) else ""
        if before in _UNSURE_MODIFIERS or after in _UNSURE_MODIFIERS:
            return None
        if after in _TIME_WORDS:
            continue
        digit_groups = [t for t in run if t[0].isdigit()]
        if len(digit_groups) > 1:
            # "45 000" or "98765 43210": several separate digit groups are not one amount.
            if before in _CURRENCY or after in _CURRENCY:
                return None
            continue
        if len(run) == 1 and _is_year(run[0]):
            continue
        value, has_multiplier, max_digits = _evaluate(run)
        if not value:
            continue
        if has_multiplier or before in _CURRENCY or after in _CURRENCY:
            strong.append(round(value))
        elif max_digits >= 100:
            plain.append(round(value))
    if strong:
        return strong[0]
    if len(plain) == 1:
        return plain[0]
    return None


def _evaluate(run: list[str]) -> tuple[float, bool, float]:
    total = 0.0
    current = 0.0
    has_multiplier = False
    max_digits = 0.0
    for tok in run:
        if tok[0].isdigit():
            number = float(tok.replace(",", ""))
            max_digits = max(max_digits, number)
            current += number
        elif tok in NUMBER_WORDS:
            current += NUMBER_WORDS[tok]
        elif tok in _HUNDREDS:
            current = (current or 1) * 100
        elif tok in _MULTIPLIERS:
            total += (current or 1) * _MULTIPLIERS[tok]
            current = 0.0
            has_multiplier = True
    return total + current, has_multiplier, max_digits


def parse_phone(text: str) -> str | None:
    """Return a 10-digit Indian mobile number (starting 6-9), or ``None``."""
    digits = re.sub(r"\D", "", text)
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10 and digits[0] in "6789":
        return digits
    return None


def parse_count(text: str) -> int | None:
    """Return the first count between 1 and 99 in the text ("3", "three", "teen", "moodu")."""
    for tok in _tokens(text):
        if tok[0].isdigit():
            value = float(tok.replace(",", ""))
            if value.is_integer() and 1 <= value <= 99:
                return int(value)
        elif tok in NUMBER_WORDS and 1 <= NUMBER_WORDS[tok] <= 99:
            return NUMBER_WORDS[tok]
    return None
