"""Copy the bundled Assist sentences into Home Assistant's custom_sentences folder."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

SOURCE = Path(__file__).parent / "sentences"
FILE_NAME = "dawarich_companion.yaml"


def available_languages() -> list[str]:
    """Languages shipped with the integration."""
    return sorted(p.name for p in SOURCE.iterdir() if (p / FILE_NAME).is_file())


async def async_install_sentences(hass: HomeAssistant, languages: list[str] | None = None) -> list[str]:
    """Write the sentence files and reload Assist's intents. Returns the files written."""
    langs = languages or [l for l in available_languages() if (hass.config.language or "en").startswith(l)] or ["en"]
    langs = [l for l in langs if l in available_languages()]

    def _copy() -> list[str]:
        written = []
        for lang in langs:
            target = Path(hass.config.path("custom_sentences", lang, FILE_NAME))
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / lang / FILE_NAME, target)
            written.append(str(target))
        return written

    written = await hass.async_add_executor_job(_copy)
    if hass.services.has_service("conversation", "reload"):
        await hass.services.async_call("conversation", "reload", blocking=True)
    _LOGGER.info("Installed Assist sentences: %s", ", ".join(written))
    return written


async def async_refresh_installed_sentences(hass: HomeAssistant) -> list[str]:
    """After an update: bring sentence files the user installed earlier up to date.

    Only files that already exist are touched – nothing is created unasked.
    """

    def _refresh() -> list[str]:
        updated = []
        for lang in available_languages():
            target = Path(hass.config.path("custom_sentences", lang, FILE_NAME))
            source = SOURCE / lang / FILE_NAME
            if target.is_file() and target.read_bytes() != source.read_bytes():
                shutil.copyfile(source, target)
                updated.append(str(target))
        return updated

    updated = await hass.async_add_executor_job(_refresh)
    if updated:
        if hass.services.has_service("conversation", "reload"):
            await hass.services.async_call("conversation", "reload", blocking=True)
        _LOGGER.info("Updated Assist sentences: %s", ", ".join(updated))
    return updated
