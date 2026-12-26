"""Whether Google can still reach the sources Home Assistant shares with it.

A source such as a helper button is often pressed by a Google Home routine through Home
Assistant Cloud. When Google is no longer linked, the button still exists and looks
healthy, but nothing can press it. Owner of reading that link. Home Assistant has no public
call for it, so this is the only module that touches the cloud integration's preferences.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components.homeassistant.exposed_entities import (
    async_get_entity_settings,
    async_listen_entity_updates,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

CLOUD_DATA = "cloud"
CLOUD_GOOGLE_ASSISTANT = "cloud.google_assistant"


def sources_google_cannot_reach(hass: HomeAssistant, entity_ids: list[str]) -> set[str]:
    """The given entities that are shared with Google while no Google account is linked.

    Silent when Home Assistant Cloud (now called Link) is absent, signed out or has Google turned off: the
    entity may then be shared some other way.
    """

    cloud = hass.data.get(CLOUD_DATA)
    prefs = _prefs(cloud)
    if (
        prefs is None
        or not getattr(cloud, "is_logged_in", False)
        or not getattr(prefs, "google_enabled", False)
        or getattr(prefs, "google_connected", True)
    ):
        return set()
    return {entity_id for entity_id in entity_ids if _is_shared(hass, entity_id)}


def async_listen_google_link(hass: HomeAssistant, changed: Callable[[], None]) -> Callable[[], None]:
    """Call `changed` when the link or what is shared changes. Returns the unsubscribe."""

    prefs = _prefs(hass.data.get(CLOUD_DATA))
    if prefs is None:
        return lambda: None

    async def prefs_updated(_prefs: Any) -> None:
        changed()

    stop_prefs = prefs.async_listen_updates(prefs_updated)
    stop_shared = async_listen_entity_updates(hass, CLOUD_GOOGLE_ASSISTANT, changed)

    @callback
    def stop() -> None:
        stop_prefs()
        stop_shared()

    return stop


def _prefs(cloud: Any) -> Any:
    return getattr(getattr(cloud, "client", None), "prefs", None)


def _is_shared(hass: HomeAssistant, entity_id: str) -> bool:
    try:
        settings = async_get_entity_settings(hass, entity_id)
    except HomeAssistantError:
        return False
    return settings.get(CLOUD_GOOGLE_ASSISTANT, {}).get("should_expose") is True
