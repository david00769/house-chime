from __future__ import annotations

import asyncio
from types import SimpleNamespace

from custom_components.house_chime.const import DOMAIN
from custom_components.house_chime.diagnostics import async_get_config_entry_diagnostics
from custom_components.house_chime.models import AnnouncementConfig, EventConfig
from custom_components.house_chime.status import initial_status
from conftest import FakeState, make_fake_hass


def test_diagnostics_report_each_event_source_and_its_health() -> None:
    config = AnnouncementConfig(
        events=[
            EventConfig(id="front_door_package", name="Package", source_entity_id="input_button.gone"),
            EventConfig(
                id="front_door_doorbell",
                name="Doorbell",
                source_entity_id="event.front_door_chime",
                source_event_types=["ring"],
            ),
        ]
    )
    hass = make_fake_hass([FakeState("event.front_door_chime", "2026-12-13T08:42:00+00:00")])
    status = initial_status(config, {})
    status["last_received_front_door_doorbell"] = "2026-12-13T08:42:00+00:00"
    hass.data = {DOMAIN: {"entry-1": {"config": config, "status": status}}}

    result = asyncio.run(async_get_config_entry_diagnostics(hass, SimpleNamespace(entry_id="entry-1")))

    assert result["event_sources"] == {
        "front_door_package": {
            "source_entity_id": "input_button.gone",
            "source_event_types": [],
            "state": None,
            "problem": "input_button.gone no longer exists",
            "last_received": None,
        },
        "front_door_doorbell": {
            "source_entity_id": "event.front_door_chime",
            "source_event_types": ["ring"],
            "state": "2026-12-13T08:42:00+00:00",
            "problem": None,
            "last_received": "2026-12-13T08:42:00+00:00",
        },
    }
