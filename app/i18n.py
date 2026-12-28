"""Minimal i18n: catalogs live in static/locales/<lang>.json (shared with the UI)."""
import json
from pathlib import Path

LANGS = ("it", "en", "es", "pt", "de", "fr", "zh-CN", "ru")
DEFAULT_LANG = "it"
LOCALES_DIR = Path(__file__).resolve().parent.parent / "static" / "locales"
_cache = {}


def normalize(lang):
    return lang if lang in LANGS else DEFAULT_LANG


def _load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _fallback():
    if "_it" not in _cache:
        _cache["_it"] = _load(LOCALES_DIR / "it.json") or {}
    return _cache["_it"]


def catalog(lang):
    lang = normalize(lang)
    if lang not in _cache:
        _cache[lang] = _load(LOCALES_DIR / f"{lang}.json") or {}
    return _cache[lang]


def t(lang, key, **params):
    text = catalog(lang).get(key)
    if text is None:
        text = _fallback().get(key, key)
    if params:
        try:
            text = text.format(**params)
        except (KeyError, IndexError, ValueError):
            pass
    return text
