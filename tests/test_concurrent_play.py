"""Two events close together: one announcement per visitor, and speakers left as they were."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from conftest import FakeState
from custom_components.house_chime import SERVICE_INGEST, SERVICE_PLAY, _register_services
from custom_components.house_chime.const import CONF_EVENT_ID, DOMAIN
from custom_components.house_chime.models import (
    AnnouncementConfig,
    ApproachDelayConfig,
    PlaybackRouteConfig,
    EventConfig,
    VoicePersonality,
    ZoneConfig,
)
from custom_components.house_chime.status import initial_status

SPEAKER = "media_player.great_room"
DOORBELL, PACKAGE = "front_door_doorbell", "front_door_package"
APPROACH = "front_door_approach"
ROOM, PERSON = "media_player.amp_room", "binary_sensor.porch_person"


class Hass:
    """A speaker whose volume follows the calls, and a Music Assistant that takes time."""

    def __init__(self) -> None:
        self.speaker = FakeState(
            SPEAKER,
            "idle",
            extra_attributes={
                "app_id": "music_assistant",
                "mass_player_type": "player",
                "volume_level": 0.3,
                "supported_features": 512 | 1048576,
            },
        )
        self.announcements = 0
        self.fail_next = False
        self.hang_next = False
        self.hang_next_source = False
        self.restore_takes = 0.0
        self.room = FakeState(
            ROOM, "idle", extra_attributes={"source": "TV", "source_list": ["TV", "Chime"]}
        )
        self.person = FakeState(PERSON, "on")
        self.handlers: dict = {}
        self.services = self
        self.states = SimpleNamespace(
            async_all=lambda: [self.speaker, self.room, self.person],
            get=lambda entity_id: self.speaker if entity_id == SPEAKER else None,
        )
        self.bus = SimpleNamespace(async_fire=lambda *args: None)
        config = AnnouncementConfig(
            voices=[VoicePersonality("v", "V", "test", {DOORBELL: "http://m/d.mp3", PACKAGE: "http://m/p.mp3",
                                                      APPROACH: "http://m/a.mp3"})],
            events=[
                EventConfig(id=DOORBELL, name="Doorbell", default_voice_id="v"),
                EventConfig(id=PACKAGE, name="Package", default_voice_id="v"),
                EventConfig(id=APPROACH, name="Approach", default_voice_id="v"),
            ],
            zones=[ZoneConfig(SPEAKER, selected=True)],
        )
        config.quiet.enabled = False
        self.entry = {
            "config": config,
            "status": initial_status(config, {}),
            "last_resolution": None,
            "last_triggered_by_event": {},
            "door_suppression_until": None,
            "approach_wait_until": None,
        }
        self.data = {DOMAIN: {"entry-1": self.entry}}
        _register_services(self)

    def has_service(self, domain: str, service: str) -> bool:
        return (domain, service) in self.handlers or domain == "music_assistant"

    def async_register(self, domain: str, service: str, handler, **_kwargs) -> None:
        self.handlers[(domain, service)] = handler

    async def async_call(self, domain, service, data, blocking=False, target=None) -> None:
        if domain == "music_assistant":
            self.speaker.extra_attributes["volume_level"] = data["announce_volume"] / 100
            if self.hang_next:
                self.hang_next = False
                await asyncio.Event().wait()
            await asyncio.sleep(0.02)
            if self.fail_next:
                self.fail_next = False
                raise RuntimeError("no sound")
            self.announcements += 1
        elif service == "select_source":
            if self.hang_next_source:
                self.hang_next_source = False
                await asyncio.Event().wait()
            if data["entity_id"] == ROOM:
                self.room.extra_attributes["source"] = data["source"]
        elif service == "volume_set":
            if blocking:
                await asyncio.sleep(self.restore_takes)

            def apply() -> None:
                self.speaker.extra_attributes["volume_level"] = data["volume_level"]

            if blocking:
                apply()
            else:  # a call nobody waits for lands later
                asyncio.get_running_loop().call_later(0.1, apply)

    async def ingest(self, event_id: str) -> dict:
        call = SimpleNamespace(data={CONF_EVENT_ID: event_id})
        return await self.handlers[(DOMAIN, SERVICE_INGEST)](call)

    async def play(self, event_id: str) -> dict:
        call = SimpleNamespace(data={CONF_EVENT_ID: event_id})
        return await self.handlers[(DOMAIN, SERVICE_PLAY)](call)

    @property
    def volume(self) -> float:
        return self.speaker.extra_attributes["volume_level"]


async def _everything_exists(hass, resolution) -> set[str]:
    return {path for path in (resolution.media_path, resolution.trigger_sound_path) if path}


async def _reachable(hass, url: str) -> int:
    return 200


@patch("custom_components.house_chime.playback._probe_playback_url", _reachable)
@patch("custom_components.house_chime.async_available_media_for_resolution", _everything_exists)
class ConcurrentPlayTest(unittest.IsolatedAsyncioTestCase):
    async def test_two_events_at_once_play_once(self) -> None:
        hass = Hass()

        results = await asyncio.gather(hass.ingest(DOORBELL), hass.ingest(DOORBELL))

        self.assertEqual(hass.announcements, 1)
        self.assertEqual([result["suppressed"] for result in results], [False, True])

    async def test_a_failed_play_does_not_suppress_the_retry(self) -> None:
        hass = Hass()
        hass.fail_next = True

        self.assertFalse((await hass.ingest(DOORBELL))["ok"])
        self.assertTrue((await hass.ingest(DOORBELL))["ok"])
        self.assertEqual(hass.announcements, 1)

    async def test_a_second_announcement_does_not_keep_the_first_ones_volume(self) -> None:
        hass = Hass()

        await asyncio.gather(hass.ingest(DOORBELL), hass.ingest(PACKAGE))
        await asyncio.sleep(0.2)

        self.assertEqual(hass.announcements, 2)
        self.assertEqual(hass.volume, 0.3)

    async def test_a_hung_play_is_a_failure_that_restores_the_volume(self) -> None:
        hass = Hass()
        hass.hang_next = True

        with patch("custom_components.house_chime.PLAY_TIMEOUT_S", 0.05, create=True):
            hung = asyncio.create_task(hass.ingest(DOORBELL))
            waiting = asyncio.create_task(hass.ingest(PACKAGE))
            done, _ = await asyncio.wait({hung, waiting}, timeout=2)
            self.addCleanup(hung.cancel)

        self.assertIn(hung, done, "the hung play never ended")
        self.assertEqual(hung.result()["errors"], ["music_assistant_playback_failed:TimeoutError"])
        self.assertTrue((await waiting)["ok"])
        await asyncio.sleep(0.2)
        self.assertEqual(hass.volume, 0.3)

    async def test_a_hung_source_switch_is_a_failure_and_later_events_play(self) -> None:
        hass = Hass()
        hass.entry["config"].playback_routes = [PlaybackRouteConfig(SPEAKER, "Chime", [ROOM])]
        hass.hang_next_source = True

        with patch("custom_components.house_chime.PLAY_TIMEOUT_S", 0.05):
            first = await asyncio.wait_for(hass.ingest(DOORBELL), 2)
            second = await asyncio.wait_for(hass.ingest(PACKAGE), 2)

        self.assertEqual(first["errors"], ["playback_route_failed:TimeoutError"])
        self.assertTrue(second["ok"], second["errors"])
        self.assertEqual(hass.announcements, 1)

    async def test_a_hung_media_check_is_a_failure_and_later_events_play(self) -> None:
        hass = Hass()
        hung = []

        async def hang_once(hass_, resolution) -> set[str]:
            if not hung:
                hung.append(True)
                await asyncio.Event().wait()
            return await _everything_exists(hass_, resolution)

        with (
            patch("custom_components.house_chime.PLAY_TIMEOUT_S", 0.05),
            patch(
                "custom_components.house_chime.async_available_media_for_resolution", hang_once
            ),
        ):
            first = await asyncio.wait_for(hass.ingest(DOORBELL), 2)
            second = await asyncio.wait_for(hass.ingest(PACKAGE), 2)

        self.assertEqual(first["errors"], ["media_check_failed:TimeoutError"])
        self.assertTrue(second["ok"], second["errors"])

    async def test_the_time_limit_does_not_cut_off_the_volume_restore(self) -> None:
        hass = Hass()
        hass.restore_takes = 0.1

        with patch("custom_components.house_chime.PLAY_TIMEOUT_S", 0.06):
            result = await asyncio.wait_for(hass.ingest(DOORBELL), 2)

        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(hass.volume, 0.3)

    async def test_a_queued_approach_is_dropped_if_the_person_has_left(self) -> None:
        hass = Hass()
        hass.entry["config"].approach_delay = ApproachDelayConfig(PERSON, 30)

        first = asyncio.create_task(hass.ingest(PACKAGE))
        await asyncio.sleep(0)
        approach = asyncio.create_task(hass.play(APPROACH))
        await asyncio.sleep(0)
        hass.person.state = "off"
        _, result = await asyncio.gather(first, approach)

        self.assertTrue(result["suppressed"])
        self.assertEqual(result["suppression_reason"], "person_left_while_queued")
        self.assertEqual(hass.announcements, 1)

    async def test_an_approach_played_by_hand_with_nobody_there_still_plays(self) -> None:
        hass = Hass()
        hass.entry["config"].approach_delay = ApproachDelayConfig(PERSON, 30)
        hass.person.state = "off"

        await asyncio.gather(hass.ingest(PACKAGE), hass.play(APPROACH))

        self.assertEqual(hass.announcements, 2)
