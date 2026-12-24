"""The diagnostics file is attached to public issues: it names nobody and nothing."""

from __future__ import annotations

import json
from types import SimpleNamespace
import unittest

from custom_components.house_chime.approach_delay import approach_sensor_warning
from custom_components.house_chime.const import DOMAIN
from custom_components.house_chime.diagnostics import async_get_config_entry_diagnostics
from custom_components.house_chime.models import (
    AnnouncementConfig,
    AnnouncementResolution,
    ApproachDelayConfig,
    DoorGuardConfig,
    EventConfig,
    ResolverRuntime,
)
from custom_components.house_chime.resolver import evaluate_door_guard
from conftest import FakeState, make_fake_hass

# Every name, id and path in the fixture carries this mark.
MARK = "zzprivate"


class DiagnosticsTest(unittest.IsolatedAsyncioTestCase):
    async def test_no_name_id_or_path_is_exported(self) -> None:
        config = AnnouncementConfig(
            approach_delay=ApproachDelayConfig(f"binary_sensor.{MARK}_porch", 30),
            door_guard=DoorGuardConfig(f"binary_sensor.{MARK}_door", 180),
            events=[
                EventConfig(
                    id="front_door_package",
                    name=f"{MARK} package",
                    source_entity_id=f"input_button.{MARK}_gone",
                    only_when_home=[f"{MARK}_alex"],
                ),
                EventConfig(
                    id="front_door_doorbell",
                    name="Doorbell",
                    source_entity_id=f"event.{MARK}_chime",
                    source_event_types=[f"{MARK}_ring"],
                ),
            ],
        )
        missing: dict[str, str] = {}  # neither sensor exists, so both warnings are set
        door_warning = evaluate_door_guard(config, ResolverRuntime(states=missing))[2]
        approach_warning = approach_sensor_warning(config.approach_delay, missing)
        self.assertIn(MARK, door_warning)
        self.assertIn(MARK, approach_warning)
        resolution = AnnouncementResolution(
            event_id="front_door_doorbell",
            ok=False,
            errors=[f"missing_media_asset:media-source://media_source/local/{MARK}.mp3"],
            warnings=[f"unavailable_zone:media_player.{MARK}_room", door_warning],
            active_context_id=f"{MARK}_alex",
            present_person_ids=[f"{MARK}_alex"],
            playback_enabled_person_ids=[f"{MARK}_alex"],
            playback_disabled_person_ids=[f"{MARK}_sam"],
            voice_id=f"{MARK}_voice",
            media_path=f"media-source://media_source/local/{MARK}.mp3",
            trigger_sound_path=f"media-source://media_source/local/{MARK}-chime.mp3",
            target_player_entity_ids=[f"media_player.{MARK}_room"],
            quiet_excluded_zone_entity_ids=[f"media_player.{MARK}_bedroom"],
            target_volume_levels={f"media_player.{MARK}_room": 0.5},
        )
        hass = make_fake_hass([FakeState(f"event.{MARK}_chime", "2026-12-13T08:42:00+00:00")])
        hass.data = {DOMAIN: {"entry-1": {
            "config": config,
            "last_resolution": resolution,
            "status": {
                "approach_delay_warning": approach_warning,
                "door_guard_warning": door_warning,
            },
        }}}

        report = await async_get_config_entry_diagnostics(
            hass, SimpleNamespace(entry_id="entry-1")
        )

        self.assertNotIn(MARK, json.dumps(report))
        # Still enough to tell why the last announcement did not play.
        self.assertEqual(report["last_resolution"]["errors"], ["missing_media_asset"])
        self.assertEqual(report["last_resolution"]["present_people_count"], 1)
        self.assertEqual(report["door_guard"]["warning"], "door_guard_sensor_missing")
        self.assertEqual(report["approach_delay"]["warning"], "approach_sensor_missing")
        self.assertTrue(report["approach_delay"]["configured"])
        package = report["announcements"]["front_door_package"]
        self.assertEqual(package["source_kind"], "input_button")
        self.assertEqual(package["source_problem"], "missing")
        self.assertEqual(package["only_when_home_count"], 1)
        self.assertIsNone(report["announcements"]["front_door_doorbell"]["source_problem"])
