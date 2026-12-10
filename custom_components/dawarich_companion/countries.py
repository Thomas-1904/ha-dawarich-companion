"""Country names in several languages, keyed by ISO 3166-1 alpha-2 code.

Dawarich stores country names in whatever language the geocoder or the import used
("Germany", "Deutschland", ...). This module maps any of those names to the ISO code
and back to one name in Home Assistant's language. No Home Assistant imports.
"""

from __future__ import annotations

import json
from pathlib import Path
import unicodedata

_NAMES: dict[str, dict[str, str]] = json.loads((Path(__file__).parent / "countries.json").read_text(encoding="utf-8"))

_ALIASES = {
    "united states of america": "US",
    "usa": "US",
    "czech republic": "CZ",
    "tschechische republik": "CZ",
    "turkey": "TR",
    "türkei": "TR",
    "russian federation": "RU",
    "great britain": "GB",
    "england": "GB",
    "scotland": "GB",
    "wales": "GB",
    "holland": "NL",
    "the netherlands": "NL",
    "republic of korea": "KR",
    "south korea": "KR",
    "vatican city": "VA",
}


def _key(text: str) -> str:
    return unicodedata.normalize("NFKC", text).strip().casefold()


_BY_NAME: dict[str, str] = {}
for _code, _langs in _NAMES.items():
    _BY_NAME[_key(_code)] = _code
    for _name in _langs.values():
        _BY_NAME.setdefault(_key(_name), _code)
_BY_NAME.update(_ALIASES)


def country_code(value: str | None) -> str | None:
    """ISO code for a code or a country name in any supported language."""
    if not value:
        return None
    return _BY_NAME.get(_key(str(value)))


def country_name(code: str | None, language: str = "en", fallback: str | None = None) -> str | None:
    """Country name in the given language (e.g. 'de' or 'de-CH'); fallback if unknown."""
    names = _NAMES.get((code or "").upper())
    if not names:
        return fallback
    lang = (language or "en").split("-")[0].lower()
    return names.get(lang) or names.get("en") or fallback


def flag(code: str | None) -> str | None:
    """Flag emoji for an ISO code."""
    if not code or len(code) != 2 or not code.isalpha():
        return None
    return "".join(chr(0x1F1E6 + ord(c) - ord("A")) for c in code.upper())
