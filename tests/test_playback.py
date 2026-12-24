from __future__ import annotations

import sys
from datetime import timedelta
from types import ModuleType
import unittest
from unittest.mock import patch

from custom_components.house_chime import playback
from custom_components.house_chime.models import AnnouncementResolution
from custom_components.house_chime.playback import (
    PlaybackMediaError,
    play_music_assistant_announcement,
)

REAL_SIGNED_PATH = playback._signed_path
ANNOUNCEMENT_FEATURES = 512 | 1048576


class FakeState:
    def __init__(self, entity_id: str, state: str, attributes: dict) -> None:
        self.entity_id = entity_id
        self.state = state
        self.attributes = attributes


class FakeStates:
    def __init__(self) -> None:
        self._states = {
            "media_player.great_room": FakeState(
                "media_player.great_room",
                "playing",
                {
                    "app_id": "music_assistant",
                    "mass_player_type": "player",
                    "volume_level": 0.3,
                    "source": "Music Assistant Queue",
                    "supported_features": ANNOUNCEMENT_FEATURES,
                },
            ),
            "media_player.bedroom": FakeState(
                "media_player.bedroom",
                "idle",
                {
                    "app_id": "music_assistant",
                    "mass_player_type": "player",
                    "volume_level": 0.2,
                    "source": "Music Assistant Queue",
                    "supported_features": ANNOUNCEMENT_FEATURES,
                },
            ),
        }

    def get(self, entity_id: str):
        return self._states.get(entity_id)


class FakeServices:
    def __init__(self, states: FakeStates) -> None:
        self.states = states
        self.calls = []

    async def async_call(
        self,
        domain: str,
        service: str,
        data: dict,
        blocking: bool = False,
        target: dict | None = None,
    ) -> None:
        self.calls.append((domain, service, data, blocking, target))
        if domain == "music_assistant" and service == "play_announcement":
            for entity_id in target["entity_id"]:
                self.states._states[entity_id].attributes["source"] = "Announcement"
        if domain == "media_player" and service == "select_source":
            raise ValueError("select_source unsupported")


class FakeHass:
    def __init__(self) -> None:
        self.states = FakeStates()
        self.services = FakeServices(self.states)
        self.config = type("Config", (), {"internal_url": "http://ha.local:8123"})()
        self.probe_status = 200


async def _fake_probe(hass, url: str) -> int:
    return hass.probe_status


async def _unsigned(hass, path: str) -> str:
    return path


class PlaybackTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        # What needs a running Home Assistant; ha_tests/test_play.py runs the real ones.
        for name, stand_in in (
            ("_probe_playback_url", _fake_probe),
            ("_signed_path", _unsigned),
            ("_ha_base_url", lambda hass: hass.config.internal_url),
        ):
            patcher = patch.object(playback, name, stand_in)
            patcher.start()
            self.addCleanup(patcher.stop)

    async def test_playback_uses_simultaneous_targets_and_restores_volume(self) -> None:
        hass = FakeHass()
        resolution = AnnouncementResolution(
            event_id="front_door_approach",
            ok=True,
            media_path="media-source://media_source/local/announcements/front-door.mp3",
            target_player_entity_ids=["media_player.great_room", "media_player.bedroom"],
            volume_level=0.8,
        )

        result = await play_music_assistant_announcement(hass, resolution)

        music_calls = [
            call for call in hass.services.calls if call[0] == "music_assistant"
        ]
        self.assertEqual(len(music_calls), 1)
        self.assertEqual(
            music_calls[0][4]["entity_id"],
            ["media_player.great_room", "media_player.bedroom"],
        )
        self.assertEqual(
            music_calls[0][2]["url"],
            "http://ha.local:8123/media/local/announcements/front-door.mp3",
        )
        self.assertEqual(music_calls[0][2]["announce_volume"], 80)

        volume_calls = [
            call for call in hass.services.calls if call[0:2] == ("media_player", "volume_set")
        ]
        self.assertEqual(volume_calls[0][2]["volume_level"], 0.3)
        self.assertEqual(volume_calls[1][2]["volume_level"], 0.2)
        self.assertIn(
            "source_restore_unsupported:media_player.great_room",
            result.warnings,
        )
        self.assertEqual(result.dispatched_group_count, 1)

    async def test_playback_passes_trigger_sound_as_pre_announce(self) -> None:
        hass = FakeHass()
        resolution = AnnouncementResolution(
            event_id="front_door_doorbell",
            ok=True,
            media_path="media-source://media_source/local/announcements/voice.mp3",
            trigger_sound_path="media-source://media_source/local/announcements/doorbell.mp3",
            target_player_entity_ids=["media_player.great_room"],
            volume_level=0.5,
        )

        await play_music_assistant_announcement(hass, resolution)

        music_call = [
            call for call in hass.services.calls if call[0] == "music_assistant"
        ][0]
        self.assertTrue(music_call[2]["use_pre_announce"])
        self.assertEqual(
            music_call[2]["pre_announce_url"],
            "http://ha.local:8123/media/local/announcements/doorbell.mp3",
        )

    async def test_playback_groups_targets_that_have_different_announcement_levels(self) -> None:
        hass = FakeHass()
        resolution = AnnouncementResolution(
            event_id="front_door_approach",
            ok=True,
            media_path="media-source://media_source/local/announcements/front-door.mp3",
            target_player_entity_ids=["media_player.great_room", "media_player.bedroom"],
            volume_level=0.8,
            target_volume_levels={
                "media_player.great_room": 0.8,
                "media_player.bedroom": 0.4,
            },
        )

        await play_music_assistant_announcement(hass, resolution)

        music_calls = [call for call in hass.services.calls if call[0] == "music_assistant"]
        self.assertEqual(len(music_calls), 2)
        by_target = {call[4]["entity_id"][0]: call[2]["announce_volume"] for call in music_calls}
        self.assertEqual(by_target, {"media_player.great_room": 80, "media_player.bedroom": 40})

    async def test_playback_cancels_before_first_group_when_door_guard_activates(self) -> None:
        hass = FakeHass()
        resolution = AnnouncementResolution(
            event_id="front_door_approach",
            ok=True,
            media_path="media-source://media_source/local/announcements/front-door.mp3",
            target_player_entity_ids=["media_player.great_room"],
            volume_level=0.8,
        )

        result = await play_music_assistant_announcement(
            hass,
            resolution,
            should_cancel=lambda: ("front_door_open", None),
        )

        self.assertEqual(result.dispatched_group_count, 0)
        self.assertEqual(result.cancelled_reason, "front_door_open")
        self.assertEqual(
            [call for call in hass.services.calls if call[0] == "music_assistant"],
            [],
        )

    async def test_playback_stops_remaining_groups_after_partial_dispatch(self) -> None:
        hass = FakeHass()
        resolution = AnnouncementResolution(
            event_id="front_door_approach",
            ok=True,
            media_path="media-source://media_source/local/announcements/front-door.mp3",
            target_player_entity_ids=["media_player.great_room", "media_player.bedroom"],
            volume_level=0.8,
            target_volume_levels={
                "media_player.great_room": 0.8,
                "media_player.bedroom": 0.4,
            },
        )
        checks = iter([(None, None), ("recent_front_door_activity", "2026-08-01T00:00:00+00:00")])

        result = await play_music_assistant_announcement(
            hass,
            resolution,
            should_cancel=lambda: next(checks),
        )

        self.assertEqual(result.dispatched_group_count, 1)
        self.assertEqual(result.cancelled_reason, "recent_front_door_activity")
        self.assertEqual(
            len([call for call in hass.services.calls if call[0] == "music_assistant"]),
            1,
        )

    async def test_local_media_is_played_from_its_signed_url(self) -> None:
        async def signed(hass, path: str) -> str:
            return f"{path}?authSig=test-signature"

        hass = FakeHass()
        resolution = AnnouncementResolution(
            event_id="front_door_doorbell",
            ok=True,
            media_path="media-source://media_source/local/announcements/voice.mp3",
            target_player_entity_ids=["media_player.great_room"],
            volume_level=0.5,
        )

        with patch.object(playback, "_signed_path", signed):
            await play_music_assistant_announcement(hass, resolution)

        music_call = [
            call for call in hass.services.calls if call[0] == "music_assistant"
        ][0]
        self.assertEqual(
            music_call[2]["url"],
            "http://ha.local:8123/media/local/announcements/voice.mp3?authSig=test-signature",
        )

    async def test_signing_helper_receives_timedelta_expiration(self) -> None:
        module_names = [
            "homeassistant",
            "homeassistant.components",
            "homeassistant.components.http",
            "homeassistant.components.http.auth",
        ]
        originals = {name: sys.modules.get(name) for name in module_names}
        calls = []

        homeassistant = ModuleType("homeassistant")
        components = ModuleType("homeassistant.components")
        http = ModuleType("homeassistant.components.http")
        auth = ModuleType("homeassistant.components.http.auth")

        def fake_async_sign_path(hass, path, expiration, use_content_user=False):
            calls.append((path, expiration, use_content_user))
            return f"{path}?authSig=test-signature"

        auth.async_sign_path = fake_async_sign_path
        sys.modules.update(
            {
                "homeassistant": homeassistant,
                "homeassistant.components": components,
                "homeassistant.components.http": http,
                "homeassistant.components.http.auth": auth,
            }
        )
        try:
            signed = await REAL_SIGNED_PATH(FakeHass(), "/media/local/test.mp3")
        finally:
            for name, original in originals.items():
                if original is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = original

        self.assertEqual(signed, "/media/local/test.mp3?authSig=test-signature")
        self.assertEqual(calls, [("/media/local/test.mp3", timedelta(seconds=300), True)])

    async def test_playback_fails_before_music_assistant_when_url_is_unreachable(self) -> None:
        hass = FakeHass()
        hass.probe_status = 401
        resolution = AnnouncementResolution(
            event_id="front_door_doorbell",
            ok=True,
            media_path="media-source://media_source/local/announcements/voice.mp3",
            target_player_entity_ids=["media_player.great_room"],
            volume_level=0.5,
        )

        with self.assertRaises(PlaybackMediaError) as err:
            await play_music_assistant_announcement(hass, resolution)

        self.assertIn("playback_url_unreachable:media:http_401", str(err.exception))
        music_calls = [
            call for call in hass.services.calls if call[0] == "music_assistant"
        ]
        self.assertEqual(music_calls, [])

    async def test_playback_fails_before_music_assistant_for_incompatible_targets(self) -> None:
        hass = FakeHass()
        hass.states._states["media_player.great_room"].state = "unavailable"
        resolution = AnnouncementResolution(
            event_id="front_door_doorbell",
            ok=True,
            media_path="media-source://media_source/local/announcements/voice.mp3",
            target_player_entity_ids=["media_player.great_room"],
            volume_level=0.5,
        )

        with self.assertRaises(PlaybackMediaError) as err:
            await play_music_assistant_announcement(hass, resolution)

        self.assertIn(
            "incompatible_playback_targets:media_player.great_room:unavailable",
            str(err.exception),
        )
        music_calls = [
            call for call in hass.services.calls if call[0] == "music_assistant"
        ]
        self.assertEqual(music_calls, [])

    async def test_playback_fails_before_music_assistant_for_raw_juke_targets(self) -> None:
        hass = FakeHass()
        hass.states._states["media_player.juke_input"] = FakeState(
            "media_player.juke_input",
            "on",
            {
                "friendly_name": "Juke Main Floor Input",
                "device_class": "receiver",
                "source": "Airplay2",
                "supported_features": 2432,
            },
        )
        resolution = AnnouncementResolution(
            event_id="front_door_doorbell",
            ok=True,
            media_path="media-source://media_source/local/announcements/voice.mp3",
            target_player_entity_ids=["media_player.juke_input"],
            volume_level=0.5,
        )

        with self.assertRaises(PlaybackMediaError) as err:
            await play_music_assistant_announcement(hass, resolution)

        self.assertIn(
            "incompatible_playback_targets:media_player.juke_input:not_music_assistant",
            str(err.exception),
        )
        music_calls = [
            call for call in hass.services.calls if call[0] == "music_assistant"
        ]
        self.assertEqual(music_calls, [])


if __name__ == "__main__":
    unittest.main()
