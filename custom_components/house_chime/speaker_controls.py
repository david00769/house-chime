"""Controls for each selected speaker: its volume, and which announcements play there."""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, EVENT_LABELS, SIGNAL_STATUS_UPDATED
from .models import AnnouncementConfig, EventConfig, ZoneConfig
from .storage import persist_config


def speaker_volumes(hass: HomeAssistant, entry: ConfigEntry) -> list[SpeakerVolume]:
    """One volume control for each selected speaker."""

    controls = [SpeakerVolume(hass, entry, zone) for zone in _selected_zones(hass, entry)]
    _forget_others(hass, entry, "number", controls)
    return controls


def speaker_switches(hass: HomeAssistant, entry: ConfigEntry) -> list[SpeakerAnnouncementSwitch]:
    """One switch for each selected speaker and enabled announcement."""

    controls = [
        SpeakerAnnouncementSwitch(hass, entry, zone, event)
        for zone in _selected_zones(hass, entry)
        for event in _config(hass, entry).events
        if event.enabled
    ]
    _forget_others(hass, entry, "switch", controls)
    return controls


class _SpeakerControl:
    """What both controls share: one speaker's saved settings, on the House Chime device."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, zone: ZoneConfig, key: str) -> None:
        self.hass = hass
        self.entry = entry
        self.speaker_id = zone.entity_id
        self._attr_unique_id = f"{entry.entry_id}_speaker_{zone.entity_id}_{key}"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.entry_id)}}
        self._attr_extra_state_attributes = {"speaker_entity_id": zone.entity_id}

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_STATUS_UPDATED, self._handle_status_update)
        )

    @callback
    def _handle_status_update(self) -> None:
        self.async_write_ha_state()

    def _save(self) -> None:
        persist_config(self.hass, self.entry, _config(self.hass, self.entry))
        self.async_write_ha_state()


class SpeakerVolume(_SpeakerControl, NumberEntity):
    """A speaker's announcement volume, as a share of the volume for all speakers."""

    _attr_icon = "mdi:volume-medium"
    _attr_mode = NumberMode.SLIDER
    _attr_native_min_value = 10
    _attr_native_max_value = 100
    _attr_native_step = 5
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, zone: ZoneConfig) -> None:
        super().__init__(hass, entry, zone, "volume")
        self._attr_name = f"{zone.name or zone.entity_id} volume"

    @property
    def native_value(self) -> float | None:
        zone = self._zone
        return round(zone.volume_multiplier * 100) if zone else None

    async def async_set_native_value(self, value: float) -> None:
        if zone := self._zone:
            zone.volume_multiplier = value / 100
            self._save()

    @property
    def _zone(self) -> ZoneConfig | None:
        zones = _selected_zones(self.hass, self.entry)
        return next((zone for zone in zones if zone.entity_id == self.speaker_id), None)


class SpeakerAnnouncementSwitch(_SpeakerControl, SwitchEntity):
    """Whether one announcement plays on one speaker."""

    _attr_icon = "mdi:speaker-message"

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, zone: ZoneConfig, event: EventConfig
    ) -> None:
        super().__init__(hass, entry, zone, event.id)
        self.event_id = event.id
        label = EVENT_LABELS.get(event.id, event.name)
        self._attr_name = f"{label} on {zone.name or zone.entity_id}"

    @property
    def is_on(self) -> bool | None:
        event = self._event
        return self.speaker_id not in event.skip_speakers if event else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._set_skipped(False)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._set_skipped(True)

    def _set_skipped(self, skipped: bool) -> None:
        if event := self._event:
            others = [item for item in event.skip_speakers if item != self.speaker_id]
            event.skip_speakers = [*others, self.speaker_id] if skipped else others
            self._save()

    @property
    def _event(self) -> EventConfig | None:
        events = _config(self.hass, self.entry).events
        return next((event for event in events if event.id == self.event_id), None)


def _config(hass: HomeAssistant, entry: ConfigEntry) -> AnnouncementConfig:
    return hass.data[DOMAIN][entry.entry_id]["config"]


def _selected_zones(hass: HomeAssistant, entry: ConfigEntry) -> list[ZoneConfig]:
    return [zone for zone in _config(hass, entry).zones if zone.selected]


def _forget_others(
    hass: HomeAssistant, entry: ConfigEntry, domain: str, controls: list[Any]
) -> None:
    """Remove the registry entries of controls that no longer exist.

    A speaker that returns under a new entity id then gets controls with the same entity ids,
    so dashboards keep working.
    """

    current = {control.unique_id for control in controls}
    registry = er.async_get(hass)
    for item in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (
            item.domain == domain
            and item.unique_id.startswith(f"{entry.entry_id}_speaker_")
            and item.unique_id not in current
        ):
            registry.async_remove(item.entity_id)
