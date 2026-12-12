"""Real Home Assistant coverage for event sources House Chime listens to itself."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.house_chime.const import CONF_ACTIVE_CONFIG, DOMAIN
from custom_components.house_chime.models import AnnouncementConfig, EventConfig

pytestmark = pytest.mark.asyncio

BUTTON = "input_button.package_arrived"
CHIME = "event.front_door_chime"


async def _setup(hass, config: AnnouncementConfig) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="House Chime",
        data={CONF_ACTIVE_CONFIG: config.to_dict()},
        entry_id="entry-1",
    )
    entry.add_to_hass(hass)
    with patch.object(
        hass.config_entries,
        "async_forward_entry_setups",
        new=AsyncMock(return_value=True),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _config() -> AnnouncementConfig:
    return AnnouncementConfig(
        events=[
            EventConfig(id="front_door_package", name="Package", source_entity_id=BUTTON),
            EventConfig(
                id="front_door_doorbell",
                name="Doorbell",
                source_entity_id=CHIME,
                source_event_types=["ring"],
            ),
        ]
    )


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_sources_play_once_per_real_delivery(hass) -> None:
    hass.states.async_set(BUTTON, "unknown")
    hass.states.async_set(CHIME, "2026-12-12T03:19:36+00:00", {"event_type": "ring"})
    played: list[str] = []

    async def fake_play(call):
        played.append(call.data["event_id"])
        return {"ok": True}

    entry = await _setup(hass, _config())
    hass.services.async_register(DOMAIN, "play", fake_play, supports_response="optional")

    # First press of a never-pressed button.
    hass.states.async_set(BUTTON, "2026-12-13T08:40:00+00:00")
    # The button is unavailable, then back with its old press time: not a delivery.
    hass.states.async_set(BUTTON, "unavailable")
    hass.states.async_set(BUTTON, "2026-12-13T08:40:00+00:00")
    # A motion event on the doorbell's entity is filtered out; a ring is not.
    hass.states.async_set(CHIME, "2026-12-13T08:41:00+00:00", {"event_type": "camera_motion"})
    hass.states.async_set(CHIME, "2026-12-13T08:42:00+00:00", {"event_type": "ring"})
    await hass.async_block_till_done()

    assert played == ["front_door_package", "front_door_doorbell"]
    status = entry.runtime_data["status"]
    assert status["last_received_front_door_package"] is not None
    assert status["last_received_front_door_doorbell"] is not None


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_a_source_that_disappears_raises_a_repair_until_it_returns(hass) -> None:
    hass.states.async_set(BUTTON, "unknown")
    hass.states.async_set(CHIME, "unknown")
    await _setup(hass, _config())
    registry = ir.async_get(hass)
    issue_id = "setup_event_source_problem_front_door_package"
    assert registry.async_get_issue(DOMAIN, issue_id) is None

    hass.states.async_remove(BUTTON)
    await hass.async_block_till_done()
    assert registry.async_get_issue(DOMAIN, issue_id) is not None

    hass.states.async_set(BUTTON, "unknown")
    await hass.async_block_till_done()
    assert registry.async_get_issue(DOMAIN, issue_id) is None


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_status_sensors_keep_their_values_across_a_restart(hass) -> None:
    from homeassistant.core import State
    from pytest_homeassistant_custom_component.common import (
        mock_restore_cache_with_extra_data,
    )

    received = "2026-12-13T08:40:00+00:00"
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State("sensor.house_chime_last_played_event", "front_door_doorbell"),
                {"native_value": "front_door_doorbell", "native_unit_of_measurement": None},
            ),
            (
                State("sensor.house_chime_package_last_received", received),
                {
                    "native_value": {
                        "__type": "<class 'datetime.datetime'>",
                        "isoformat": received,
                    },
                    "native_unit_of_measurement": None,
                },
            ),
        ],
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="House Chime",
        data={CONF_ACTIVE_CONFIG: _config().to_dict()},
        entry_id="entry-1",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get("sensor.house_chime_last_played_event").state == "front_door_doorbell"
    assert hass.states.get("sensor.house_chime_package_last_received").state == received
    # Not restored, so a fresh value replaces it at once.
    assert hass.states.get("sensor.house_chime_last_failed_event").state == "unknown"


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_a_speaker_offline_past_the_grace_raises_a_repair(hass, freezer) -> None:
    from datetime import timedelta

    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    from custom_components.house_chime.models import ZoneConfig
    from custom_components.house_chime.repairs import SPEAKER_GRACE_SECONDS

    speaker = "media_player.main_floor"
    hass.states.async_set(speaker, "unavailable")
    await _setup(
        hass,
        AnnouncementConfig(zones=[ZoneConfig(speaker, "Main Floor", selected=True)]),
    )
    registry = ir.async_get(hass)
    issue_id = "setup_speakers_unavailable"
    assert registry.async_get_issue(DOMAIN, issue_id) is None

    freezer.tick(timedelta(seconds=SPEAKER_GRACE_SECONDS - 60))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert registry.async_get_issue(DOMAIN, issue_id) is None

    freezer.tick(timedelta(seconds=65))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert registry.async_get_issue(DOMAIN, issue_id) is not None

    hass.states.async_set(speaker, "idle")
    await hass.async_block_till_done()
    assert registry.async_get_issue(DOMAIN, issue_id) is None


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_a_restored_failure_clears_when_an_announcement_then_succeeds(hass) -> None:
    from homeassistant.core import State
    from pytest_homeassistant_custom_component.common import (
        mock_restore_cache_with_extra_data,
    )

    import custom_components.house_chime as house_chime
    from custom_components.house_chime.models import AnnouncementResolution

    code = "missing_media_asset:media-source://media_source/local/x.mp3"
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State("sensor.house_chime_last_failure_reason", "Missing media asset", {"reason_code": code}),
                {"native_value": "Missing media asset", "native_unit_of_measurement": None},
            ),
        ],
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="House Chime",
        data={CONF_ACTIVE_CONFIG: _config().to_dict()},
        entry_id="entry-1",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    sensor = "sensor.house_chime_last_failure_reason"
    assert hass.states.get(sensor).attributes["reason_code"] == code
    assert hass.states.get(sensor).state != "unknown"

    house_chime._record_and_publish_status(
        hass,
        entry.runtime_data,
        AnnouncementResolution(event_id="front_door_doorbell", ok=True),
        outcome="played",
    )
    await hass.async_block_till_done()
    assert hass.states.get(sensor).state == "unknown"


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_an_event_without_a_pre_sound_can_be_saved_with_a_source(hass) -> None:
    """Home Assistant's media selector rejects an empty default, so a form with one could
    never be saved."""

    hass.states.async_set(CHIME, "unknown", {"event_types": ["ring"]})
    config = AnnouncementConfig(events=[EventConfig(id="front_door_doorbell", name="Doorbell")])
    entry = await _setup(hass, config)

    flow = await hass.config_entries.options.async_init(entry.entry_id)
    for step in ("announcements", "events", "event_front_door_doorbell"):
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": step}
        )
    assert flow["step_id"] == "event_front_door_doorbell"

    result = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {"source_entity_id": CHIME, "source_event_types": ["ring"]},
    )

    assert result["type"] == "create_entry"
    (doorbell,) = result["data"][CONF_ACTIVE_CONFIG]["events"]
    assert doorbell["source_entity_id"] == CHIME
    assert doorbell["source_event_types"] == ["ring"]
    assert not doorbell["common_trigger_sound"]
