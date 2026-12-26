"""Speaker volumes for House Chime."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .speaker_controls import speaker_volumes


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    """Expose one announcement volume for each selected speaker."""

    async_add_entities(speaker_volumes(hass, entry))
