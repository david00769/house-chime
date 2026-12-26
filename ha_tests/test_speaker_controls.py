"""The volume and announcement controls of each speaker, in a real Home Assistant."""

from __future__ import annotations

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.house_chime.const import CONF_ACTIVE_CONFIG, DOMAIN
from custom_components.house_chime.models import (
    AnnouncementConfig,
    EventConfig,
    VoicePersonality,
    ZoneConfig,
)

pytestmark = pytest.mark.asyncio

PACKAGE = "front_door_package"
SPEAKER = {
    "app_id": "music_assistant",
    "mass_player_type": "player",
    "supported_features": 512 | 1048576,
}
VOLUME = "number.house_chime_bedroom_volume"
SWITCH = "switch.house_chime_package_on_bedroom"


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_a_speaker_is_controlled_from_the_dashboard(hass) -> None:
    def speaker(entity_id: str, name: str, state: str = "idle") -> None:
        hass.states.async_set(entity_id, state, {**SPEAKER, "friendly_name": name})

    async def call(domain: str, service: str, **data):
        answer = await hass.services.async_call(
            domain, service, data, blocking=True, return_response=domain == DOMAIN
        )
        await hass.async_block_till_done()
        return answer

    async def targets() -> dict[str, float]:
        return (await call(DOMAIN, "resolve", event_id=PACKAGE))["target_volume_levels"]

    speaker("media_player.hall", "Hall")
    speaker("media_player.bedroom", "Bedroom")
    config = AnnouncementConfig(
        voices=[VoicePersonality("v", "V", "test", {PACKAGE: "http://ha.local/voice.mp3"})],
        events=[
            EventConfig(id=PACKAGE, name="Front door package", default_voice_id="v"),
            EventConfig(id="front_door_approach", name="Approach", enabled=False),
        ],
        zones=[
            ZoneConfig("media_player.hall", "Hall", selected=True),
            ZoneConfig("media_player.bedroom", "Bedroom", selected=True),
            ZoneConfig("media_player.garage", "Garage"),
        ],
        normal_volume=0.8,
    )
    entry = MockConfigEntry(
        domain=DOMAIN, title="House Chime", data={CONF_ACTIVE_CONFIG: config.to_dict()}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # One volume for each selected speaker, one switch for each enabled announcement on it.
    assert sorted(hass.states.async_entity_ids(["number", "switch"])) == [
        VOLUME,
        "number.house_chime_hall_volume",
        SWITCH,
        "switch.house_chime_package_on_hall",
    ]
    assert (hass.states.get(VOLUME).state, hass.states.get(SWITCH).state) == ("100", "on")

    running = entry.runtime_data
    await call("number", "set_value", entity_id=VOLUME, value=50)
    assert hass.states.get(VOLUME).state == "50"
    assert await targets() == {"media_player.hall": 0.8, "media_player.bedroom": 0.4}

    await call("switch", "turn_off", entity_id=SWITCH)
    assert hass.states.get(SWITCH).state == "off"
    assert await targets() == {"media_player.hall": 0.8}

    # A control does not reload House Chime, which would forget what it just played.
    assert entry.runtime_data is running
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert (hass.states.get(VOLUME).state, hass.states.get(SWITCH).state) == ("50", "off")

    # The settings follow the speaker to a new entity id, and its controls
    # keep their entity ids, so a dashboard still works.
    speaker("media_player.bedroom", "Bedroom", "unavailable")
    speaker("media_player.bedroom_2", "Bedroom")
    saved = await call(
        DOMAIN, "set_speakers", entity_ids=["media_player.hall", "media_player.bedroom_2"]
    )
    assert saved["ok"]
    assert (hass.states.get(VOLUME).state, hass.states.get(SWITCH).state) == ("50", "off")
    assert hass.states.get(VOLUME).attributes["speaker_entity_id"] == "media_player.bedroom_2"
    registry = er.async_get(hass)
    assert registry.async_get("number.house_chime_bedroom_volume_2") is None

    await call("switch", "turn_on", entity_id=SWITCH)
    assert await targets() == {"media_player.hall": 0.8, "media_player.bedroom_2": 0.4}
    assert await hass.config_entries.async_unload(entry.entry_id)
