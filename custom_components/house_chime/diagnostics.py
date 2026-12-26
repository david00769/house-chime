"""Diagnostics support for House Chime."""

from __future__ import annotations

from typing import Any

from .const import DOMAIN
from .sources import source_problem


def _code(text: str | None) -> str | None:
    """The reason code of an error or warning, without the entity id or path after it."""
    return text.split(":", 1)[0] if text else None


def _resolution(resolution: Any) -> dict[str, Any]:
    """What happened to the last event, as codes and counts.

    This is a list of what may leave the house, so a field added to the resolution is not
    exported until it is added here.
    """
    return {
        "event_id": resolution.event_id,
        "ok": resolution.ok,
        "suppressed": resolution.suppressed,
        "suppression_reason": _code(resolution.suppression_reason),
        "errors": [_code(error) for error in resolution.errors],
        "warnings": [_code(warning) for warning in resolution.warnings],
        "quiet_active": resolution.quiet_active,
        "volume_level": resolution.volume_level,
        "has_trigger_sound": bool(resolution.trigger_sound_path),
        "present_people_count": len(resolution.present_person_ids),
        "playback_enabled_people_count": len(resolution.playback_enabled_person_ids),
        "playback_disabled_people_count": len(resolution.playback_disabled_person_ids),
        "target_speaker_count": len(resolution.target_player_entity_ids),
        "quiet_excluded_speaker_count": len(resolution.quiet_excluded_zone_entity_ids),
    }


def _announcement(event: Any, states: dict[str, str], status: dict[str, Any]) -> dict[str, Any]:
    """One announcement's setup: the kind of source and its health, never its entity id."""
    source = event.source_entity_id
    problem = source_problem(source, states)
    return {
        "enabled": event.enabled,
        "only_when_home_count": len(event.only_when_home),
        "skip_speakers_count": len(event.skip_speakers),
        "source_kind": source.split(".", 1)[0] if source else None,
        "source_event_types_count": len(event.source_event_types),
        "source_problem": (states.get(source) or "missing") if problem else None,
        "last_received": status.get(f"last_received_{event.id}"),
    }


async def async_get_config_entry_diagnostics(hass: Any, entry: Any) -> dict[str, Any]:
    """Return diagnostics that name no person, room, entity or file."""

    data = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    config = data.get("config")
    last_resolution = data.get("last_resolution")
    approach_delay = getattr(config, "approach_delay", None)
    door_guard = getattr(config, "door_guard", None)
    status = data.get("status", {})
    states = {state.entity_id: state.state for state in hass.states.async_all()}
    return {
        "entry_id": entry.entry_id,
        "config_version": getattr(config, "version", None),
        "people_count": len(getattr(config, "people", [])) if config else 0,
        "zones_count": len(getattr(config, "zones", [])) if config else 0,
        "voices_count": len(getattr(config, "voices", [])) if config else 0,
        "events_count": len(getattr(config, "events", [])) if config else 0,
        "approach_delay": {
            "configured": bool(
                getattr(approach_delay, "sensor_entity_id", None)
            ),
            "delay_seconds": getattr(
                approach_delay,
                "delay_seconds",
                None,
            ),
            "sensor_state": status.get("approach_delay_sensor_state"),
            "waiting": status.get("approach_waiting", False),
            "wait_started_at": status.get("approach_wait_started_at"),
            "wait_until": status.get("approach_wait_until"),
            "last_cancellation_reason": status.get(
                "last_approach_wait_cancellation_reason"
            ),
            "warning": _code(status.get("approach_delay_warning")),
        },
        "door_guard": {
            "configured": bool(
                getattr(door_guard, "sensor_entity_id", None)
            ),
            "cooldown_seconds": getattr(
                door_guard,
                "cooldown_seconds",
                None,
            ),
            "sensor_state": status.get("door_guard_sensor_state"),
            "suppression_active": status.get(
                "approach_suppression_active",
                False,
            ),
            "suppression_reason": status.get(
                "approach_suppression_reason",
            ),
            "suppression_until": status.get(
                "approach_suppression_until",
            ),
            "warning": _code(status.get("door_guard_warning")),
        },
        "announcements": {
            event.id: _announcement(event, states, status)
            for event in getattr(config, "events", [])
        },
        "last_resolution": _resolution(last_resolution) if last_resolution else None,
    }
