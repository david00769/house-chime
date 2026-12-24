"""A whole announcement in a real Home Assistant, with a fake Music Assistant."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from homeassistant.core import ServiceCall
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.house_chime.const import CONF_ACTIVE_CONFIG, DOMAIN
from custom_components.house_chime.models import (
    AnnouncementConfig,
    EventConfig,
    VoicePersonality,
    ZoneConfig,
)

pytestmark = pytest.mark.asyncio

SPEAKER = "media_player.1_great_room"
DOORBELL = "front_door_doorbell"
MEDIA = "media-source://media_source/local/bell.mp3"


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_two_presses_play_one_signed_announcement(hass, tmp_path: Path, aioclient_mock) -> None:
    (tmp_path / "media").mkdir()
    (tmp_path / "media" / "bell.mp3").write_bytes(b"x")
    hass.config.config_dir = str(tmp_path)
    hass.config.media_dirs = {"local": str(tmp_path / "media")}
    hass.config.internal_url = "http://ha.local:8123"
    assert await async_setup_component(hass, "media_source", {})
    hass.states.async_set(SPEAKER, "idle", {
        "app_id": "music_assistant", "mass_player_type": "player",
        "volume_level": 0.3, "supported_features": 512 | 1048576})
    played: list[dict] = []

    async def play(call: ServiceCall) -> None:
        await asyncio.sleep(0)
        played.append(dict(call.data))

    hass.services.async_register("music_assistant", "play_announcement", play)
    hass.services.async_register("media_player", "volume_set", play_nothing)
    aioclient_mock.get("http://ha.local:8123/media/local/bell.mp3", status=206)
    config = AnnouncementConfig(
        voices=[VoicePersonality("v", "V", "test", {DOORBELL: MEDIA})],
        events=[EventConfig(id=DOORBELL, name="Doorbell", default_voice_id="v")],
        zones=[ZoneConfig(SPEAKER, selected=True)],
    )
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_ACTIVE_CONFIG: config.to_dict()})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    results = await asyncio.gather(*(
        hass.services.async_call(DOMAIN, "ingest_event", {"event_id": DOORBELL},
                                 blocking=True, return_response=True)
        for _ in range(2)))
    await hass.async_block_till_done()

    assert [result["errors"] for result in results if not result["suppressed"]] == [[]]
    assert len(played) == 1
    assert entry.runtime_data["last_triggered_by_event"][DOORBELL].endswith("+00:00")
    assert played[0]["url"].startswith("http://ha.local:8123/media/local/bell.mp3?authSig=")
    assert await hass.config_entries.async_unload(entry.entry_id)


async def play_nothing(call: ServiceCall) -> None:
    return None
