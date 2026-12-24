from __future__ import annotations

from types import SimpleNamespace
import unittest

from custom_components.house_chime import SERVICE_INGEST
from custom_components.house_chime.const import CONF_EVENT_ID, DOMAIN, EVENT_FRONT_DOOR_PACKAGE
from custom_components.house_chime.models import AnnouncementConfig, EventConfig
from test_door_guard_service import fake_hass


class EventSourceIngestTest(unittest.IsolatedAsyncioTestCase):
    async def test_ingest_refuses_an_event_that_listens_to_its_own_source(self) -> None:
        """One route per event: a source and an automation would both play."""

        config = AnnouncementConfig(
            events=[
                EventConfig(
                    id=EVENT_FRONT_DOOR_PACKAGE,
                    name="Package",
                    source_entity_id="input_button.package_arrived",
                )
            ]
        )
        hass, data = fake_hass(config, [])

        result = await hass.services.handlers[(DOMAIN, SERVICE_INGEST)](
            SimpleNamespace(data={CONF_EVENT_ID: EVENT_FRONT_DOOR_PACKAGE})
        )

        self.assertFalse(result["ok"])
        self.assertEqual(
            result["errors"],
            ["event_source_configured:input_button.package_arrived"],
        )
        self.assertEqual(data["last_triggered_by_event"], {})
        self.assertEqual(hass.services.calls, [])
