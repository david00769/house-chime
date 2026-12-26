from __future__ import annotations

import unittest
from datetime import datetime, timedelta

from custom_components.house_chime.models import (
    AnnouncementConfig,
    DoorGuardConfig,
    EventConfig,
    PersonConfig,
    QuietConfig,
    ResolverRuntime,
    VoicePersonality,
    ZoneConfig,
)
from custom_components.house_chime.resolver import resolve_announcement


NOON = datetime.fromisoformat("2026-05-15T14:00:00")


def sample_config() -> AnnouncementConfig:
    return AnnouncementConfig(
        people=[
            PersonConfig(
                id="alex",
                name="Alex",
                entity_id="person.alex",
                default_voice_id="samantha",
            ),
            PersonConfig(
                id="sam",
                name="Sam",
                entity_id="person.sam",
                default_voice_id="pierce",
            ),
        ],
        person_priority=["alex", "sam"],
        default_context_id="sam",
        zones=[
            ZoneConfig(entity_id="media_player.great_room", selected=True),
            ZoneConfig(entity_id="media_player.bedroom", selected=True, quiet_excluded=True),
            ZoneConfig(entity_id="media_player.pool_deck", selected=False),
        ],
        voices=[
            VoicePersonality(
                id="samantha",
                name="Samantha",
                source="chatterbox",
                media_by_event={
                    "front_door_approach": "media-source://media_source/local/announcements/samantha-front-door.mp3"
                },
            ),
            VoicePersonality(
                id="pierce",
                name="Pierce",
                source="chatterbox",
                media_by_event={
                    "front_door_package": "media-source://media_source/local/announcements/pierce-package.mp3",
                    "front_door_doorbell": "media-source://media_source/local/announcements/pierce-doorbell.mp3",
                },
            ),
        ],
        events=[
            EventConfig(
                id="front_door_approach",
                name="Front door approach",
                default_voice_id="samantha",
                common_trigger_sound="media-source://media_source/local/announcements/axel-f.mp3",
            ),
            EventConfig(
                id="front_door_package",
                name="Front door package",
                default_voice_id="pierce",
            ),
            EventConfig(
                id="front_door_doorbell",
                name="Front door doorbell",
                default_voice_id="pierce",
            ),
        ],
        quiet=QuietConfig(enabled=True, start="22:00", end="08:00", volume_multiplier=0.5),
        normal_volume=0.8,
    )


class ResolverTest(unittest.TestCase):
    def test_open_door_intentionally_suppresses_approach_before_media_validation(self) -> None:
        config = sample_config()
        config.door_guard = DoorGuardConfig("binary_sensor.front_door", 180)
        runtime = ResolverRuntime(
            states={"binary_sensor.front_door": "on"},
            available_media=set(),
        )

        resolution = resolve_announcement(
            config,
            "front_door_approach",
            runtime,
            now=datetime.fromisoformat("2026-05-15T14:00:00+00:00"),
        )

        self.assertTrue(resolution.ok)
        self.assertTrue(resolution.suppressed)
        self.assertEqual(resolution.suppression_reason, "front_door_open")
        self.assertEqual(resolution.errors, [])

    def test_recent_door_activity_suppresses_approach_until_deadline(self) -> None:
        config = sample_config()
        config.door_guard = DoorGuardConfig("binary_sensor.front_door", 180)
        now = datetime.fromisoformat("2026-05-15T14:00:00+00:00")
        deadline = (now + timedelta(seconds=90)).isoformat()
        runtime = ResolverRuntime(
            states={"binary_sensor.front_door": "off"},
            door_suppression_until=deadline,
        )

        resolution = resolve_announcement(
            config,
            "front_door_approach",
            runtime,
            now=now,
        )

        self.assertTrue(resolution.ok)
        self.assertTrue(resolution.suppressed)
        self.assertEqual(
            resolution.suppression_reason,
            "recent_front_door_activity",
        )
        self.assertEqual(resolution.suppression_until, deadline)

    def test_expired_door_deadline_allows_approach(self) -> None:
        config = sample_config()
        config.door_guard = DoorGuardConfig("binary_sensor.front_door", 180)
        now = datetime.fromisoformat("2026-05-15T14:00:00+00:00")
        runtime = ResolverRuntime(
            states={
                "binary_sensor.front_door": "off",
                "person.alex": "home",
                "media_player.great_room": "idle",
                "media_player.bedroom": "idle",
            },
            available_media={
                "media-source://media_source/local/announcements/samantha-front-door.mp3",
                "media-source://media_source/local/announcements/axel-f.mp3",
            },
            door_suppression_until=(now - timedelta(seconds=1)).isoformat(),
        )

        resolution = resolve_announcement(
            config,
            "front_door_approach",
            runtime,
            now=now,
        )

        self.assertTrue(resolution.ok)
        self.assertFalse(resolution.suppressed)

    def test_door_guard_never_suppresses_package_or_doorbell(self) -> None:
        config = sample_config()
        config.door_guard = DoorGuardConfig("binary_sensor.front_door", 180)
        runtime = ResolverRuntime(
            states={
                "binary_sensor.front_door": "on",
                "person.sam": "home",
                "media_player.great_room": "idle",
                "media_player.bedroom": "idle",
            },
            available_media={
                "media-source://media_source/local/announcements/pierce-package.mp3",
                "media-source://media_source/local/announcements/pierce-doorbell.mp3",
            },
        )

        for event_id in ("front_door_package", "front_door_doorbell"):
            with self.subTest(event_id=event_id):
                resolution = resolve_announcement(
                    config,
                    event_id,
                    runtime,
                    now=datetime.fromisoformat("2026-05-15T14:00:00"),
                )

                self.assertTrue(resolution.ok)
                self.assertFalse(resolution.suppressed)

    def test_missing_unknown_and_unavailable_door_sensor_fail_open_with_warning(self) -> None:
        config = sample_config()
        config.door_guard = DoorGuardConfig("binary_sensor.front_door", 180)
        for sensor_state, warning_kind in (
            (None, "missing"),
            ("unknown", "unknown"),
            ("unavailable", "unavailable"),
        ):
            with self.subTest(sensor_state=sensor_state):
                states = {
                    "person.alex": "home",
                    "media_player.great_room": "idle",
                    "media_player.bedroom": "idle",
                }
                if sensor_state is not None:
                    states["binary_sensor.front_door"] = sensor_state
                runtime = ResolverRuntime(
                    states=states,
                    available_media={
                        "media-source://media_source/local/announcements/samantha-front-door.mp3",
                        "media-source://media_source/local/announcements/axel-f.mp3",
                    },
                )

                resolution = resolve_announcement(
                    config,
                    "front_door_approach",
                    runtime,
                    now=datetime.fromisoformat("2026-05-15T14:00:00"),
                )

                self.assertTrue(resolution.ok)
                self.assertFalse(resolution.suppressed)
                self.assertIn(
                    (
                        f"door_guard_sensor_{warning_kind}:"
                        "binary_sensor.front_door"
                    ),
                    resolution.warnings,
                )

    def test_unavailable_sensor_does_not_cancel_an_existing_cooldown(self) -> None:
        config = sample_config()
        config.door_guard = DoorGuardConfig("binary_sensor.front_door", 180)
        now = datetime.fromisoformat("2026-05-15T14:00:00+00:00")
        deadline = (now + timedelta(seconds=90)).isoformat()

        resolution = resolve_announcement(
            config,
            "front_door_approach",
            ResolverRuntime(
                states={"binary_sensor.front_door": "unavailable"},
                door_suppression_until=deadline,
            ),
            now=now,
        )

        self.assertTrue(resolution.ok)
        self.assertTrue(resolution.suppressed)
        self.assertEqual(
            resolution.suppression_reason,
            "recent_front_door_activity",
        )
        self.assertEqual(resolution.suppression_until, deadline)
        self.assertIn(
            "door_guard_sensor_unavailable:binary_sensor.front_door",
            resolution.warnings,
        )

    def test_resolves_active_person_voice_media_and_targets(self) -> None:
        config = sample_config()
        runtime = ResolverRuntime(
            states={
                "person.alex": "home",
                "person.sam": "home",
                "media_player.great_room": "idle",
                "media_player.bedroom": "idle",
            },
            available_media={
                "media-source://media_source/local/announcements/samantha-front-door.mp3",
                "media-source://media_source/local/announcements/axel-f.mp3",
            },
        )

        resolution = resolve_announcement(
            config,
            "front_door_approach",
            runtime,
            now=datetime.fromisoformat("2026-05-15T14:00:00"),
        )

        self.assertTrue(resolution.ok)
        self.assertEqual(resolution.active_context_id, "alex")
        self.assertEqual(resolution.voice_id, "samantha")
        self.assertEqual(
            resolution.media_path,
            "media-source://media_source/local/announcements/samantha-front-door.mp3",
        )
        self.assertEqual(
            resolution.trigger_sound_path,
            "media-source://media_source/local/announcements/axel-f.mp3",
        )
        self.assertEqual(
            resolution.target_player_entity_ids,
            ["media_player.great_room", "media_player.bedroom"],
        )
        self.assertEqual(resolution.volume_level, 0.8)
        self.assertEqual(
            resolution.target_volume_levels,
            {
                "media_player.great_room": 0.8,
                "media_player.bedroom": 0.8,
            },
        )
        self.assertEqual(resolution.present_person_ids, ["alex", "sam"])
        self.assertEqual(resolution.playback_enabled_person_ids, ["alex", "sam"])

    def test_muted_priority_person_does_not_silence_enabled_person(self) -> None:
        config = sample_config()
        config.people[0].playback_enabled_when_home = False
        runtime = ResolverRuntime(
            states={
                "person.alex": "home",
                "person.sam": "home",
                "media_player.great_room": "idle",
                "media_player.bedroom": "idle",
            },
            available_media={
                "media-source://media_source/local/announcements/pierce-package.mp3",
            },
        )

        resolution = resolve_announcement(
            config,
            "front_door_package",
            runtime,
            now=datetime.fromisoformat("2026-05-15T14:00:00"),
        )

        self.assertTrue(resolution.ok)
        self.assertFalse(resolution.suppressed)
        self.assertEqual(resolution.active_context_id, "sam")
        self.assertEqual(resolution.playback_enabled_person_ids, ["sam"])
        self.assertEqual(resolution.playback_disabled_person_ids, ["alex"])

    def test_all_present_people_muted_is_an_intentional_suppression(self) -> None:
        config = sample_config()
        for person in config.people:
            person.playback_enabled_when_home = False
        runtime = ResolverRuntime(
            states={
                "person.alex": "home",
                "person.sam": "home",
            }
        )

        resolution = resolve_announcement(
            config,
            "front_door_package",
            runtime,
            now=datetime.fromisoformat("2026-05-15T14:00:00"),
        )

        self.assertTrue(resolution.ok)
        self.assertTrue(resolution.suppressed)
        self.assertEqual(resolution.suppression_reason, "all_present_people_muted")
        self.assertEqual(resolution.playback_disabled_person_ids, ["alex", "sam"])

    def test_an_event_limited_to_some_people_plays_only_while_one_is_home(self) -> None:
        config = sample_config()
        package = next(event for event in config.events if event.id == "front_door_package")
        package.only_when_home = ["alex"]
        for voice in config.voices:
            voice.media_by_event = {event.id: "chime.mp3" for event in config.events}
        speakers = {zone.entity_id: "idle" for zone in config.zones}

        def outcome(event_id: str, **home: str) -> tuple[bool, str | None]:
            resolution = resolve_announcement(
                config,
                event_id,
                ResolverRuntime(
                    states={**speakers, **{f"person.{name}": state for name, state in home.items()}}
                ),
                now=datetime.fromisoformat("2026-05-15T14:00:00"),
            )
            self.assertTrue(resolution.ok, resolution.errors)
            return resolution.suppressed, resolution.suppression_reason

        quiet = (True, "required_person_not_home")
        self.assertEqual(outcome("front_door_package", alex="home"), (False, None))
        self.assertEqual(outcome("front_door_package", alex="home", sam="home"), (False, None))
        self.assertEqual(outcome("front_door_package", alex="not_home", sam="home"), quiet)
        self.assertEqual(outcome("front_door_package", alex="unavailable", sam="home"), quiet)
        self.assertEqual(outcome("front_door_package", alex="not_home", sam="not_home"), quiet)
        # Only that event is limited.
        self.assertEqual(outcome("front_door_doorbell", alex="not_home", sam="home"), (False, None))

        # Playback switches still apply on top.
        for person in config.people:
            person.playback_enabled_when_home = False
        self.assertEqual(outcome("front_door_package", alex="home"), (True, "all_present_people_muted"))

        # Someone removed from the household does not make the event play for everyone else.
        package.only_when_home = ["moved_out"]
        self.assertEqual(outcome("front_door_package", alex="home"), quiet)

    def test_an_event_leaves_out_the_speakers_it_skips(self) -> None:
        config = sample_config()
        config.quiet.enabled = False
        config.zones = [
            ZoneConfig("media_player.downstairs", "Downstairs", selected=True),
            ZoneConfig("media_player.bedroom", "Bedroom", selected=True),
        ]
        package = next(event for event in config.events if event.id == "front_door_package")
        package.skip_speakers = ["media_player.bedroom"]
        for voice in config.voices:
            voice.media_by_event = {event.id: "chime.mp3" for event in config.events}
        states = {
            "person.alex": "home",
            "media_player.downstairs": "idle",
            "media_player.bedroom": "idle",
        }

        def resolve(event_id: str):
            return resolve_announcement(
                config,
                event_id,
                ResolverRuntime(states=states),
                now=datetime.fromisoformat("2026-05-15T14:00:00"),
            )

        self.assertEqual(
            resolve("front_door_package").target_player_entity_ids, ["media_player.downstairs"]
        )
        # Only that event skips it.
        self.assertEqual(
            resolve("front_door_doorbell").target_player_entity_ids,
            ["media_player.downstairs", "media_player.bedroom"],
        )

        # It never falls back to a skipped speaker.
        states["media_player.downstairs"] = "unavailable"
        offline = resolve("front_door_package")
        self.assertEqual(offline.target_player_entity_ids, [])
        self.assertIn("no_target_zones", offline.errors)

        # Switched off everywhere is a choice, not a failure.
        package.skip_speakers = ["media_player.bedroom", "media_player.downstairs"]
        silent = resolve("front_door_package")
        self.assertEqual(
            (silent.ok, silent.suppressed, silent.suppression_reason),
            (True, True, "skips_every_speaker"),
        )

    def test_a_speaker_back_under_a_new_id_keeps_its_settings(self) -> None:
        config = sample_config()
        config.zones = [
            ZoneConfig("media_player.old", "Bedroom", selected=True, volume_multiplier=0.5),
            ZoneConfig("media_player.hall", "Hall", selected=True),
        ]
        config.quiet.excluded_zone_entity_ids = ["media_player.old"]
        for event in config.events:
            event.skip_speakers = ["media_player.old"] if event.id == "front_door_package" else []
        old, hall = config.zones
        new = ZoneConfig("media_player.new", "Bedroom")
        twin = ZoneConfig("media_player.twin", "Bedroom")

        def after(*saves):
            changed = AnnouncementConfig.from_dict(config.to_dict())
            for available, selected in saves:
                changed.choose_speakers(available, {zone.entity_id for zone in selected})
            package = next(item for item in changed.events if item.id == "front_door_package")
            volumes = {zone.entity_id: zone.volume_multiplier for zone in changed.zones}
            return package.skip_speakers, changed.quiet.excluded_zone_entity_ids, volumes

        moved = (["media_player.new"], ["media_player.new"])
        kept = (["media_player.old"], ["media_player.old"])
        *settings, volumes = after(([new, hall], [new, hall]))
        self.assertEqual(tuple(settings), moved)
        self.assertEqual(volumes, {"media_player.new": 0.5, "media_player.hall": 1.0})
        # Also when it was dropped in one save and chosen in a later one.
        *settings, volumes = after(([hall], [hall]), ([new, hall], [new, hall]))
        self.assertEqual(tuple(settings), moved)
        self.assertEqual(volumes["media_player.new"], 0.5)
        # Not when the name matches two, or when the old one is still there.
        *settings, volumes = after(([new, twin, hall], [new, twin, hall]))
        self.assertEqual((tuple(settings), volumes["media_player.new"]), (kept, 1.0))
        *settings, volumes = after(([old, new, hall], [new, hall]))
        self.assertEqual((tuple(settings), volumes["media_player.new"]), (kept, 1.0))

    def test_quiet_window_reduces_volume_and_excludes_quiet_zone(self) -> None:
        config = sample_config()
        runtime = ResolverRuntime(
            states={
                "person.alex": "home",
                "media_player.great_room": "idle",
                "media_player.bedroom": "idle",
            },
            available_media={
                "media-source://media_source/local/announcements/samantha-front-door.mp3",
                "media-source://media_source/local/announcements/axel-f.mp3",
            },
        )

        resolution = resolve_announcement(
            config,
            "front_door_approach",
            runtime,
            now=datetime.fromisoformat("2026-05-15T23:15:00"),
        )

        self.assertTrue(resolution.ok)
        self.assertTrue(resolution.quiet_active)
        self.assertEqual(resolution.volume_level, 0.4)
        self.assertEqual(resolution.target_volume_levels, {"media_player.great_room": 0.4})
        self.assertEqual(resolution.target_player_entity_ids, ["media_player.great_room"])
        self.assertEqual(resolution.quiet_excluded_zone_entity_ids, ["media_player.bedroom"])

    def test_target_multiplier_softens_only_the_configured_speaker(self) -> None:
        config = sample_config()
        config.zones[1].volume_multiplier = 0.5
        runtime = ResolverRuntime(
            states={
                "person.alex": "home",
                "media_player.great_room": "idle",
                "media_player.bedroom": "idle",
            },
            available_media={
                "media-source://media_source/local/announcements/samantha-front-door.mp3",
                "media-source://media_source/local/announcements/axel-f.mp3",
            },
        )

        resolution = resolve_announcement(
            config,
            "front_door_approach",
            runtime,
            now=datetime.fromisoformat("2026-05-15T14:00:00"),
        )

        self.assertTrue(resolution.ok)
        self.assertEqual(resolution.volume_level, 0.8)
        self.assertEqual(
            resolution.target_volume_levels,
            {
                "media_player.great_room": 0.8,
                "media_player.bedroom": 0.4,
            },
        )

    def test_missing_media_asset_fails_loudly(self) -> None:
        config = sample_config()
        runtime = ResolverRuntime(
            states={"person.alex": "home", "media_player.great_room": "idle"},
            available_media=set(),
        )

        resolution = resolve_announcement(
            config,
            "front_door_approach",
            runtime,
            now=datetime.fromisoformat("2026-05-15T14:00:00"),
        )

        self.assertFalse(resolution.ok)
        self.assertIn(
            "missing_media_asset:media-source://media_source/local/announcements/samantha-front-door.mp3",
            resolution.errors,
        )

    def test_missing_trigger_sound_asset_fails_loudly(self) -> None:
        config = sample_config()
        runtime = ResolverRuntime(
            states={"person.alex": "home", "media_player.great_room": "idle"},
            available_media={
                "media-source://media_source/local/announcements/samantha-front-door.mp3"
            },
        )

        resolution = resolve_announcement(
            config,
            "front_door_approach",
            runtime,
            now=datetime.fromisoformat("2026-05-15T14:00:00"),
        )

        self.assertFalse(resolution.ok)
        self.assertIn(
            "missing_trigger_sound_asset:media-source://media_source/local/announcements/axel-f.mp3",
            resolution.errors,
        )

    def test_duplicate_window_suppresses_event(self) -> None:
        config = sample_config()
        now = datetime.fromisoformat("2026-05-15T14:00:00")
        runtime = ResolverRuntime(
            states={"person.alex": "home", "media_player.great_room": "idle"},
            last_triggered_by_event={
                "front_door_approach": (now - timedelta(seconds=10)).isoformat()
            },
        )

        resolution = resolve_announcement(config, "front_door_approach", runtime, now=now)

        self.assertFalse(resolution.ok)
        self.assertTrue(resolution.suppressed)
        self.assertIn("duplicate_suppressed:front_door_approach", resolution.errors)

    def test_unavailable_zone_warns_and_is_removed_from_targets(self) -> None:
        config = sample_config()
        runtime = ResolverRuntime(
            states={
                "person.alex": "home",
                "media_player.great_room": "unavailable",
                "media_player.bedroom": "idle",
            }
        )

        resolution = resolve_announcement(
            config,
            "front_door_approach",
            runtime,
            now=datetime.fromisoformat("2026-05-15T14:00:00"),
        )

        self.assertTrue(resolution.ok)
        self.assertEqual(resolution.target_player_entity_ids, ["media_player.bedroom"])
        self.assertIn("unavailable_zone:media_player.great_room", resolution.warnings)

    def test_missing_zone_warns_and_is_removed_from_targets(self) -> None:
        config = sample_config()
        runtime = ResolverRuntime(
            states={
                "person.alex": "home",
                "media_player.bedroom": "idle",
            }
        )

        resolution = resolve_announcement(
            config,
            "front_door_approach",
            runtime,
            now=datetime.fromisoformat("2026-05-15T14:00:00"),
        )

        self.assertTrue(resolution.ok)
        self.assertEqual(resolution.target_player_entity_ids, ["media_player.bedroom"])
        self.assertIn("missing_zone:media_player.great_room", resolution.warnings)


if __name__ == "__main__":
    unittest.main()
