"""Diagnostics support for House Chime."""

from __future__ import annotations

from typing import Any

from .const import DOMAIN, EVENT_FRONT_DOOR_APPROACH
from .sources import source_problem


async def async_get_config_entry_diagnostics(hass: Any, entry: Any) -> dict[str, Any]:
    """Return non-secret integration diagnostics."""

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
            "sensor_entity_id": getattr(
                approach_delay,
                "sensor_entity_id",
                None,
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
            "warning": status.get("approach_delay_warning"),
        },
        "door_guard": {
            "configured": bool(
                getattr(door_guard, "sensor_entity_id", None)
            ),
            "sensor_entity_id": getattr(
                door_guard,
                "sensor_entity_id",
                None,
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
            "warning": status.get("door_guard_warning"),
        },
        "event_sources": {
            event.id: {
                "source_entity_id": event.source_entity_id,
                "source_event_types": list(event.source_event_types),
                "state": states.get(event.source_entity_id) if event.source_entity_id else None,
                "problem": source_problem(event.source_entity_id, states),
                "last_received": status.get(f"last_received_{event.id}"),
            }
            for event in getattr(config, "events", [])
            if event.id != EVENT_FRONT_DOOR_APPROACH
        },
        "last_resolution": last_resolution.to_dict() if last_resolution else None,
    }
