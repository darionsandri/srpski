"""Serbian Cyrillic -> Latin transliteration (lossless, one-to-one by letter)."""

_MAP = {
    "А": "A", "Б": "B", "В": "V", "Г": "G", "Д": "D", "Ђ": "Đ", "Е": "E", "Ж": "Ž", "З": "Z",
    "И": "I", "Ј": "J", "К": "K", "Л": "L", "Љ": "Lj", "М": "M", "Н": "N", "Њ": "Nj", "О": "O",
    "П": "P", "Р": "R", "С": "S", "Т": "T", "Ћ": "Ć", "У": "U", "Ф": "F", "Х": "H", "Ц": "C",
    "Ч": "Č", "Џ": "Dž", "Ш": "Š",
}
_MAP.update({k.lower(): v.lower() for k, v in list(_MAP.items())})

def to_latin(text: str) -> str:
    return "".join(_MAP.get(ch, ch) for ch in text)

def has_cyrillic(text: str) -> bool:
    return any("\u0400" <= ch <= "\u04FF" for ch in text)

_STRIP = str.maketrans({"č": "c", "ć": "c", "š": "s", "ž": "z", "đ": "dj"})

def fold(text: str) -> str:
    """Lowercase, drop diacritics and punctuation — for tolerant transcript matching."""
    t = text.lower().translate(_STRIP)
    t = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in t)
    return " ".join(t.split())
