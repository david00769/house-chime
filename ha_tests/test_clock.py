"""Wall-clock rules follow Home Assistant's time zone, and stored instants are UTC."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.house_chime.const import CONF_ACTIVE_CONFIG, DOMAIN
from custom_components.house_chime.models import AnnouncementConfig, EventConfig, QuietConfig

pytestmark = pytest.mark.asyncio


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_bedtime_is_judged_in_the_configured_time_zone(hass, freezer) -> None:
    await hass.config.async_set_time_zone("Australia/Melbourne")
    freezer.move_to("2026-05-15T12:00:00+00:00")  # 22:00 in Melbourne, noon by UTC
    config = AnnouncementConfig(
        events=[EventConfig(id="front_door_doorbell", name="Doorbell")],
        quiet=QuietConfig(enabled=True, start="21:00", end="07:00"),
    )
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_ACTIVE_CONFIG: config.to_dict()})
    entry.add_to_hass(hass)
    with patch.object(
        hass.config_entries, "async_forward_entry_setups", new=AsyncMock(return_value=True)
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)

    result = await hass.services.async_call(
        DOMAIN, "resolve", {"event_id": "front_door_doorbell"}, blocking=True, return_response=True
    )

    assert result["quiet_active"] is True
