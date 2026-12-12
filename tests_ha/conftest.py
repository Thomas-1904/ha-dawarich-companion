"""Fixtures."""

from unittest.mock import patch

import pytest

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components in every test."""
    yield


@pytest.fixture(autouse=True)
def skip_http_frontend(hass):
    """The flow tests do not need the web server or the frontend."""
    hass.config.components.update({"http", "frontend"})
    with patch("custom_components.dawarich_companion.async_setup", return_value=True):
        yield


@pytest.fixture(autouse=True)
def no_release_check():
    """The update entity would ask GitHub; tests have no network."""
    with patch("custom_components.dawarich_companion.update.async_fetch_latest_release", return_value=None):
        yield
