import json
from pathlib import Path
from typing import Dict, Optional, Set

_LOCALES_DIR = Path(__file__).parent / "locales"
SUPPORTED_LANGUAGES = ("ru", "tt", "en")
DEFAULT_LANGUAGE = "ru"

_catalogs: Dict[str, dict] = {}


def _load_catalog(lang: str) -> dict:
    if lang not in _catalogs:
        path = _LOCALES_DIR / f"{lang}.json"
        with open(path, encoding="utf-8") as f:
            _catalogs[lang] = json.load(f)
    return _catalogs[lang]


def t(key: str, lang: str = DEFAULT_LANGUAGE, **kwargs) -> str:
    """Lightweight dict-based translation lookup.

    Falls back to ru if the key is missing in the requested language, and to the
    raw key itself if it's missing everywhere (so a missing translation is visibly
    broken rather than silently swallowed).
    """
    lang = lang if lang in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE

    template = _load_catalog(lang).get(key)
    if template is None and lang != DEFAULT_LANGUAGE:
        template = _load_catalog(DEFAULT_LANGUAGE).get(key)
    if template is None:
        return key

    return template.format(**kwargs) if kwargs else template


def menu_variants(key: str) -> Set[str]:
    """All translated variants of a reply-keyboard button label, across every
    supported language. Reply keyboards send back the button's literal text as
    the message text, so a handler that only matches the Russian string would
    silently stop responding for tt/en users -- use this in `F.text.in_(...)`
    filters instead of `F.text == "<russian literal>"`.
    """
    return {t(key, lang) for lang in SUPPORTED_LANGUAGES}


def normalize_language(language_code: Optional[str]) -> str:
    """Maps a raw Telegram language_code (e.g. 'tt-RU', 'en-US') to a supported language."""
    if not language_code:
        return DEFAULT_LANGUAGE
    base = language_code.split("-")[0].lower()
    return base if base in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE
