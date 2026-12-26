"""A source shared with Google while no Google account is linked, on a real Home Assistant."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component

from custom_components.house_chime.const import DOMAIN

from ha_tests.test_event_sources import BUTTON, CHIME, _config, _setup

pytestmark = pytest.mark.asyncio

GOOGLE = "cloud.google_assistant"
ISSUE = "setup_event_source_google_unlinked_front_door_package"


class _Preferences:
    """The part of CloudPreferences House Chime uses, where the cloud's packages are absent."""

    def __init__(self, hass) -> None:
        self._listeners: list = []

    async def async_initialize(self) -> None:
        """Match the real store."""

    def async_listen_updates(self, listener):
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    async def async_update(self, **values) -> None:
        self.__dict__.update(values)
        for listener in list(self._listeners):
            await listener(self)


async def _cloud(hass, *, connected: bool, enabled: bool = True, logged_in: bool = True):
    """Home Assistant Cloud's own preferences store when it can be imported."""
    try:
        from homeassistant.components.cloud.prefs import CloudPreferences
    except ImportError:
        CloudPreferences = _Preferences
    prefs = CloudPreferences(hass)
    await prefs.async_initialize()
    await prefs.async_update(google_enabled=enabled, google_connected=connected)
    hass.data["cloud"] = SimpleNamespace(
        is_logged_in=logged_in, client=SimpleNamespace(prefs=prefs)
    )
    return prefs


async def _start(hass, *, shared: bool = True):
    assert await async_setup_component(hass, "homeassistant", {})
    if shared:
        async_expose_entity(hass, GOOGLE, BUTTON, True)
    hass.states.async_set(BUTTON, "unknown")
    hass.states.async_set(CHIME, "unknown")
    return await _setup(hass, _config())


def _issue(hass):
    return ir.async_get(hass).async_get_issue(DOMAIN, ISSUE)


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_losing_the_google_link_raises_a_repair_until_it_is_back(hass) -> None:
    prefs = await _cloud(hass, connected=True)
    await _start(hass)
    assert _issue(hass) is None

    await prefs.async_update(google_connected=False)
    await hass.async_block_till_done()
    issue = _issue(hass)
    assert issue is not None
    assert issue.translation_placeholders == {"event_name": "Package", "source": BUTTON}

    await prefs.async_update(google_connected=True)
    await hass.async_block_till_done()
    assert _issue(hass) is None


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_a_link_already_lost_at_startup_is_reported_and_unsharing_clears_it(hass) -> None:
    await _cloud(hass, connected=False)
    entry = await _start(hass)
    assert _issue(hass) is not None
    # The doorbell's source is not shared with Google, so it is not reported.
    assert (
        ir.async_get(hass).async_get_issue(
            DOMAIN, "setup_event_source_google_unlinked_front_door_doorbell"
        )
        is None
    )

    async_expose_entity(hass, GOOGLE, BUTTON, False)
    await hass.async_block_till_done()
    assert _issue(hass) is None

    # Nothing is left listening after an unload.
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert hass.data["cloud"].client.prefs._listeners == []


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_a_shared_sensor_is_not_reported_because_google_never_operates_it(hass) -> None:
    await _cloud(hass, connected=False)
    await _start(hass)
    async_expose_entity(hass, GOOGLE, CHIME, True)
    await hass.async_block_till_done()
    issue_id = "setup_event_source_google_unlinked_front_door_doorbell"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


@pytest.mark.usefixtures("enable_custom_integrations")
async def test_a_reload_keeps_the_repair_and_one_listener(hass) -> None:
    prefs = await _cloud(hass, connected=False)
    entry = await _start(hass)
    listeners = len(prefs._listeners)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _issue(hass) is not None
    assert len(prefs._listeners) == listeners == 1


@pytest.mark.usefixtures("enable_custom_integrations")
@pytest.mark.parametrize(
    ("cloud", "shared"),
    [
        (None, True),
        ({"connected": False}, False),
        ({"connected": False, "enabled": False}, True),
        ({"connected": False, "logged_in": False}, True),
    ],
    ids=["no cloud", "not shared", "google off", "signed out"],
)
async def test_no_repair_when_google_is_not_the_route(hass, cloud, shared) -> None:
    if cloud is not None:
        await _cloud(hass, **cloud)
    await _start(hass, shared=shared)
    assert _issue(hass) is None
