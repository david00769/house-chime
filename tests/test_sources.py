from __future__ import annotations

import pytest

from custom_components.house_chime.models import AnnouncementConfig, EventConfig
from custom_components.house_chime.sources import (
    event_sources,
    source_delivers,
    source_problem,
)

PRESS_1 = "2026-12-13T08:40:00.000+00:00"
PRESS_2 = "2026-12-13T08:41:00.000+00:00"


@pytest.mark.parametrize(
    ("entity_id", "old", "new", "attributes", "event_types", "expected"),
    [
        # Buttons and event entities: the state is the time of the last press or event.
        ("input_button.package", PRESS_1, PRESS_2, {}, [], True),
        ("button.package", PRESS_1, PRESS_2, {}, [], True),
        # A button that has never been pressed is unknown; its first press is real.
        ("input_button.package", "unknown", PRESS_1, {}, [], True),
        # Back from unavailable with its old press time: not a new press.
        ("input_button.package", "unavailable", PRESS_1, {}, [], False),
        # Created at startup or reload: never a delivery.
        ("input_button.package", None, PRESS_1, {}, [], False),
        ("input_button.package", PRESS_1, "unavailable", {}, [], False),
        ("input_button.package", PRESS_1, None, {}, [], False),
        ("event.front_door_chime", PRESS_1, PRESS_2, {"event_type": "ring"}, [], True),
        ("event.front_door_chime", PRESS_1, PRESS_2, {"event_type": "ring"}, ["ring"], True),
        ("event.front_door_motion", PRESS_1, PRESS_2, {"event_type": "camera_motion"}, ["ring"], False),
        ("event.front_door_motion", PRESS_1, PRESS_2, {}, ["ring"], False),
        # On/off sources: only a clean off -> on.
        ("binary_sensor.package", "off", "on", {}, [], True),
        ("input_boolean.package", "off", "on", {}, [], True),
        ("binary_sensor.package", "unavailable", "on", {}, [], False),
        ("binary_sensor.package", "unknown", "on", {}, [], False),
        ("binary_sensor.package", None, "on", {}, [], False),
        ("binary_sensor.package", "on", "off", {}, [], False),
        # Other domains are not sources.
        ("sensor.package", "1", "2", {}, [], False),
    ],
)
def test_source_delivers(entity_id, old, new, attributes, event_types, expected) -> None:
    assert source_delivers(entity_id, old, new, attributes, event_types) is expected


@pytest.mark.parametrize(
    ("entity_id", "states", "expected"),
    [
        ("input_button.package", {}, "input_button.package no longer exists"),
        ("input_button.package", {"input_button.package": "unavailable"}, "input_button.package is unavailable"),
        # Never pressed: healthy.
        ("input_button.package", {"input_button.package": "unknown"}, None),
        ("event.front_door_chime", {"event.front_door_chime": "unknown"}, None),
        ("event.front_door_chime", {"event.front_door_chime": PRESS_1}, None),
        ("binary_sensor.package", {"binary_sensor.package": "unknown"}, "binary_sensor.package is unknown"),
        ("binary_sensor.package", {"binary_sensor.package": "off"}, None),
        (None, {}, None),
    ],
)
def test_source_problem(entity_id, states, expected) -> None:
    assert source_problem(entity_id, states) == expected


def test_event_sources_lists_enabled_package_and_doorbell_sources_only() -> None:
    config = AnnouncementConfig(
        events=[
            EventConfig(id="front_door_package", name="Package", source_entity_id="input_button.package"),
            EventConfig(
                id="front_door_doorbell",
                name="Doorbell",
                enabled=False,
                source_entity_id="event.front_door_chime",
            ),
            EventConfig(id="front_door_approach", name="Approach", source_entity_id="binary_sensor.x"),
        ]
    )

    assert [event.id for event in event_sources(config)] == ["front_door_package"]
