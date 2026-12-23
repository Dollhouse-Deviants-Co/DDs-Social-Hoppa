"""i18n: language is data, not code.

Locale strings live as JSON data files under locales/<code>.json, keyed by
stable string keys (the same keys quiz_items.text_key references). Adding a
language is adding a data file — never a code change. RTL languages
(ar/he/ur) are first-class: locale files carry a "dir" field and the
frontend mirrors layout from it.
"""
import json
import os

_LOCALES_DIR = os.path.join(os.path.dirname(__file__), "locales")
_cache = {}


def load_locale(code: str) -> dict:
    if code not in _cache:
        path = os.path.join(_LOCALES_DIR, f"{code}.json")
        if not os.path.exists(path):
            path = os.path.join(_LOCALES_DIR, "en.json")
        with open(path, encoding="utf-8") as fh:
            _cache[code] = json.load(fh)
    return _cache[code]


def t(key: str, locale: str = "en", **kwargs) -> str:
    strings = load_locale(locale).get("strings", {})
    template = strings.get(key) or load_locale("en").get("strings", {}).get(key, key)
    return template.format(**kwargs) if kwargs else template
