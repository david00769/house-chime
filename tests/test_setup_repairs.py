"""Setup Repairs for event sources and speakers that stay offline."""

from __future__ import annotations

import asyncio
import contextlib
import sys
import types
from datetime import datetime, timedelta, timezone

from custom_components.house_chime.models import AnnouncementConfig, EventConfig, ZoneConfig
from custom_components.house_chime.repairs import (
    SPEAKER_GRACE_SECONDS,
    async_sync_setup_issues,
    next_speaker_check_seconds,
)

NOW = datetime(2026, 12, 13, 8, 40, tzinfo=timezone.utc)


@contextlib.contextmanager
def issue_registry_spy():
    created: dict[str, dict] = {}
    deleted: list[str] = []
    registry = types.ModuleType("homeassistant.helpers.issue_registry")
    registry.IssueSeverity = types.SimpleNamespace(WARNING="warning")
    registry.async_create_issue = lambda hass, domain, issue_id, **kw: created.__setitem__(issue_id, kw)
    registry.async_delete_issue = lambda hass, domain, issue_id: deleted.append(issue_id)
    helpers = types.ModuleType("homeassistant.helpers")
    helpers.issue_registry = registry
    homeassistant = types.ModuleType("homeassistant")
    homeassistant.helpers = helpers
    names = ("homeassistant", "homeassistant.helpers", "homeassistant.helpers.issue_registry")
    originals = {name: sys.modules.get(name) for name in names}
    sys.modules.update(dict(zip(names, (homeassistant, helpers, registry))))
    try:
        yield created, deleted
    finally:
        for name, original in originals.items():
            if original is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = original


def sync(config, states, **kwargs):
    with issue_registry_spy() as (created, deleted):
        asyncio.run(async_sync_setup_issues("hass", config, states, **kwargs))
    return created, deleted


def package_config(**event_kwargs) -> AnnouncementConfig:
    return AnnouncementConfig(
        events=[EventConfig(id="front_door_package", name="Package", **event_kwargs)]
    )


def test_deleted_event_source_raises_a_repair_naming_the_event() -> None:
    created, _ = sync(package_config(source_entity_id="input_button.package_arrived"), {})

    issue = created["setup_event_source_problem_front_door_package"]
    assert issue["translation_key"] == "event_source_problem"
    assert issue["translation_placeholders"] == {
        "event_name": "Package",
        "problem": "input_button.package_arrived no longer exists",
    }


def test_restored_or_unset_event_source_clears_its_repair() -> None:
    created, deleted = sync(
        package_config(source_entity_id="input_button.package_arrived"),
        {"input_button.package_arrived": "unknown"},
    )
    assert "setup_event_source_problem_front_door_package" not in created
    assert "setup_event_source_problem_front_door_package" in deleted

    created, deleted = sync(package_config(), {})
    assert "setup_event_source_problem_front_door_package" in deleted


def test_disabled_event_source_raises_nothing() -> None:
    created, _ = sync(package_config(enabled=False, source_entity_id="input_button.gone"), {})
    assert "setup_event_source_problem_front_door_package" not in created


def speaker_config() -> AnnouncementConfig:
    return AnnouncementConfig(
        zones=[
            ZoneConfig("media_player.main_floor", "Main Floor", selected=True),
            ZoneConfig("media_player.upper_level", "Upper Level", selected=True),
            ZoneConfig("media_player.pool", "Pool", selected=False),
        ]
    )


def test_speakers_offline_past_the_grace_raise_one_repair() -> None:
    down_since = {
        "media_player.main_floor": NOW - timedelta(seconds=SPEAKER_GRACE_SECONDS + 1),
        "media_player.upper_level": NOW - timedelta(seconds=30),
    }
    created, _ = sync(speaker_config(), {}, speakers_down_since=down_since, now=NOW)

    issue = created["setup_speakers_unavailable"]
    assert issue["translation_key"] == "speakers_unavailable"
    assert issue["translation_placeholders"] == {
        "speakers": "media_player.main_floor",
        "minutes": "10",
    }


def test_a_short_speaker_flap_raises_nothing_and_clears_an_old_repair() -> None:
    created, deleted = sync(
        speaker_config(),
        {},
        speakers_down_since={"media_player.main_floor": NOW - timedelta(seconds=30)},
        now=NOW,
    )
    assert "setup_speakers_unavailable" not in created
    assert "setup_speakers_unavailable" in deleted


def test_next_speaker_check_is_when_the_first_pending_speaker_crosses_the_grace() -> None:
    down_since = {
        "media_player.main_floor": NOW - timedelta(seconds=SPEAKER_GRACE_SECONDS + 1),
        "media_player.upper_level": NOW - timedelta(seconds=100),
    }
    assert next_speaker_check_seconds(down_since, NOW) == SPEAKER_GRACE_SECONDS - 100
    assert next_speaker_check_seconds({}, NOW) is None
