"""Copy the bundled Assist sentences into Home Assistant's custom_sentences folder."""

from __future__ import annotations

import hashlib
import logging
import shutil
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SOURCE = Path(__file__).parent / "sentences"
FILE_NAME = "dawarich_companion.yaml"
# Languages shipped with the integration. Fixed list, because it is needed in the event loop,
# where reading the folder would block; a test compares it with the folder.
LANGUAGES = ("de", "en")

# SHA-256 of the files as 2026.12.9–2026.12.13 installed them, before the hash was stored.
EARLIER_HASHES = {
    "de": "97b0b6c3addf5f49e46179438e562cecb600ae695abeb59a314c8be21fe52a82",
    "en": "4266b77250bd6f0ebd38be1fbf6c5ed9734e8f8ce9fd81ac3dfb862d6d7956eb",
}


def _store(hass: HomeAssistant) -> Store[dict[str, str]]:
    """Language -> SHA-256 of the file this integration wrote last."""
    return Store(hass, 1, f"{DOMAIN}.sentences")


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


async def _reload_assist(hass: HomeAssistant) -> None:
    if hass.services.has_service("conversation", "reload"):
        await hass.services.async_call("conversation", "reload", blocking=True)


async def async_install_sentences(hass: HomeAssistant, languages: list[str] | None = None) -> list[str]:
    """Write the sentence files and reload Assist's intents. Returns the files written."""
    langs = languages or [l for l in LANGUAGES if (hass.config.language or "en").startswith(l)] or ["en"]
    langs = [l for l in langs if l in LANGUAGES]

    def _copy() -> dict[str, tuple[str, str]]:
        written = {}
        for lang in langs:
            target = Path(hass.config.path("custom_sentences", lang, FILE_NAME))
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / lang / FILE_NAME, target)
            written[lang] = (str(target), _hash(target))
        return written

    result = await hass.async_add_executor_job(_copy)
    store = _store(hass)
    await store.async_save({**(await store.async_load() or {}), **{lang: digest for lang, (_, digest) in result.items()}})
    await _reload_assist(hass)
    written = [path for path, _ in result.values()]
    _LOGGER.info("Installed Assist sentences: %s", ", ".join(written))
    return written


async def async_refresh_installed_sentences(hass: HomeAssistant) -> list[str]:
    """After an update: bring sentence files the user installed earlier up to date.

    Only files that already exist and are exactly as this integration wrote them are touched.
    A file the user edited stays as it is, and nothing is created unasked.
    """
    store = _store(hass)
    known = await store.async_load() or {}

    def _refresh() -> tuple[list[str], list[str], dict[str, str]]:
        updated, edited, hashes = [], [], dict(known)
        for lang in LANGUAGES:
            target = Path(hass.config.path("custom_sentences", lang, FILE_NAME))
            if not target.is_file():
                hashes.pop(lang, None)
                continue
            source = SOURCE / lang / FILE_NAME
            installed, shipped = _hash(target), _hash(source)
            if installed == shipped:
                hashes[lang] = shipped
            elif installed in (known.get(lang), EARLIER_HASHES.get(lang)):
                shutil.copyfile(source, target)
                hashes[lang] = shipped
                updated.append(str(target))
            elif known.get(lang) != shipped:
                edited.append(str(target))
        return updated, edited, hashes

    updated, edited, hashes = await hass.async_add_executor_job(_refresh)
    if hashes != known:
        await store.async_save(hashes)
    if edited:
        _LOGGER.info(
            "Assist sentences with your own changes are not updated: %s. "
            "The action install_sentences replaces them with the current version",
            ", ".join(edited),
        )
    if updated:
        await _reload_assist(hass)
        _LOGGER.info("Updated Assist sentences: %s", ", ".join(updated))
    return updated


async def async_forget_sentences(hass: HomeAssistant) -> None:
    """Remove the stored hashes (the sentence files stay)."""
    await _store(hass).async_remove()
