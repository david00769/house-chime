"""Event sources: the entities House Chime listens to for Package and Doorbell.

Owner of what a source is, when a state change on it delivers its event, and when it
needs attention. Home Assistant wiring lives in `__init__.py`; Repairs in `repairs.py`.
"""

from __future__ import annotations

from typing import Any

from .const import EVENT_FRONT_DOOR_APPROACH, STATE_UNAVAILABLE, STATE_UNKNOWN
from .models import AnnouncementConfig, EventConfig

#: Entities whose state is the time of their last press or event.
TIMESTAMP_SOURCE_DOMAINS = ("event", "button", "input_button")
#: Entities that turn on when the event happens.
ON_OFF_SOURCE_DOMAINS = ("binary_sensor", "input_boolean")
SOURCE_DOMAINS = TIMESTAMP_SOURCE_DOMAINS + ON_OFF_SOURCE_DOMAINS
#: Sources another system presses or turns on. The others report what a device saw.
OPERATED_SOURCE_DOMAINS = ("button", "input_button", "input_boolean")


def _domain(entity_id: str) -> str:
    return entity_id.split(".", 1)[0]


def event_sources(config: AnnouncementConfig) -> list[EventConfig]:
    """Enabled events that have a source. Approach has its own presence sensor instead."""

    return [
        event
        for event in config.events
        if event.enabled and event.source_entity_id and event.id != EVENT_FRONT_DOOR_APPROACH
    ]


def operated_sources(config: AnnouncementConfig) -> list[str]:
    """The sources that stay silent unless a person, automation or assistant operates them."""

    return [
        event.source_entity_id
        for event in event_sources(config)
        if event.source_entity_id and _domain(event.source_entity_id) in OPERATED_SOURCE_DOMAINS
    ]


def source_delivers(
    entity_id: str,
    old_state: str | None,
    new_state: str | None,
    new_attributes: dict[str, Any] | None,
    event_types: list[str],
) -> bool:
    """Whether this state change on a source is its event happening.

    Creation (no old state) is never a delivery, so a restart or reload stays quiet. A
    button or event entity that comes back from unavailable reports its old time, so that
    is not a delivery either; one that has never fired is unknown, and its first change is.
    """

    if old_state is None or new_state in (None, STATE_UNAVAILABLE, STATE_UNKNOWN):
        return False
    domain = _domain(entity_id)
    if domain in TIMESTAMP_SOURCE_DOMAINS:
        if old_state == STATE_UNAVAILABLE or new_state == old_state:
            return False
        if domain == "event" and event_types:
            return (new_attributes or {}).get("event_type") in event_types
        return True
    if domain in ON_OFF_SOURCE_DOMAINS:
        return old_state == "off" and new_state == "on"
    return False


def source_problem(entity_id: str | None, states: dict[str, str]) -> str | None:
    """Why a source cannot deliver its event, or None when it can (or none is set)."""

    if not entity_id:
        return None
    state = states.get(entity_id)
    if state is None:
        return f"{entity_id} no longer exists"
    if state == STATE_UNAVAILABLE:
        return f"{entity_id} is unavailable"
    if state == STATE_UNKNOWN and _domain(entity_id) not in TIMESTAMP_SOURCE_DOMAINS:
        return f"{entity_id} is unknown"
    return None
