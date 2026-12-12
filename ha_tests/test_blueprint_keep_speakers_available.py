"""The "Keep House Chime's speakers available" blueprint, run as a real automation in Home Assistant."""

from __future__ import annotations

import asyncio
import shutil
from datetime import timedelta
from pathlib import Path

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.components.automation import DATA_COMPONENT as AUTOMATIONS
from homeassistant.core import CoreState, HomeAssistant, ServiceCall
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

BLUEPRINT = (Path(__file__).resolve().parents[1]
             / "blueprints/automation/david00769/keep_speakers_available.yaml")
PRESENCE = "device_tracker.amplifier"
ZONE = "media_player.amplifier_zone"
SPEAKERS = "sensor.house_chime_selected_target_zones"


CLOCK = {}


@pytest.fixture(autouse=True)
def _fixed_clock(freezer):
    """Start every test at 12:01. The blueprint also runs a recovery check every quarter hour, and
    a test whose simulated minutes crossed one on the real clock would start an extra run. From
    12:01 the tests' jumps of up to 13 minutes stay clear of it."""
    freezer.move_to("2026-01-01T12:01:00+00:00")
    CLOCK["freezer"] = freezer


class Calls:
    """Records the calls to the services the blueprint uses, in place of the real ones."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.notify: list[dict] = []
        self.reload: list[dict] = []
        self.set_speakers: list[dict] = []
        self.created: list[dict] = []
        self.dismissed: list[dict] = []
        self.volume: list[dict] = []
        hass.services.async_register("media_player", "volume_set", lambda c: self.volume.append(dict(c.data)))
        hass.services.async_register("notify", "phone", lambda c: self.notify.append(dict(c.data)))
        hass.services.async_register("persistent_notification", "create",
                                     lambda c: self.created.append(dict(c.data)))
        hass.services.async_register("persistent_notification", "dismiss",
                                     lambda c: self.dismissed.append(dict(c.data)))
        hass.services.async_register("logbook", "log", lambda c: None)
        hass.services.async_register("house_chime", "set_speakers",
                                     lambda c: self.set_speakers.append(dict(c.data)))

        async def reload(call: ServiceCall) -> None:
            self.reload.append(dict(call.data))
        hass.services.async_register("homeassistant", "reload_config_entry", reload)


async def _setup(hass: HomeAssistant, tmp_path: Path, *, rematch: bool = False,
                 presence: str = "home", zone: str = "idle", notify: str = "notify.phone",
                 min_volume: int = 0) -> Calls:
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints/automation/david00769"
    target.mkdir(parents=True)
    shutil.copy(BLUEPRINT, target / BLUEPRINT.name)
    hass.states.async_set(PRESENCE, presence)
    hass.states.async_set(ZONE, zone, {"friendly_name": "Amplifier Zone"})
    for component in ("homeassistant",):
        assert await async_setup_component(hass, component, {})
    calls = Calls(hass)
    assert await async_setup_component(hass, "automation", {"automation": {"use_blueprint": {
        "path": f"david00769/{BLUEPRINT.name}",
        "input": {"presence": PRESENCE, "reachable": ZONE, "notify_action": notify,
                  "rematch_speakers": rematch, "min_speaker_volume": min_volume},
    }}})
    await hass.async_block_till_done()
    return calls


async def _start(hass: HomeAssistant) -> None:
    """Finish starting Home Assistant: automations set up before then attach their triggers now."""
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    for _ in range(2000):   # the start run begins, and waits out the alert delay
        if _running(hass):
            return
        await asyncio.sleep(0)
    raise AssertionError("the start run did not begin")


def _running(hass: HomeAssistant) -> bool:
    """Whether the automation has a run in progress."""
    return any(entity.action_script.is_running for entity in hass.data[AUTOMATIONS].entities)


async def _step(hass: HomeAssistant, minutes: float, until=lambda: True, fire_all: bool = False) -> None:
    """Move the clock past a delay a run is waiting out, and let the run finish.

    Waiting for Home Assistant to settle would sit out the delay in real time, because a run in a
    delay counts as unsettled. So the frozen clock is moved on by `minutes` and the time event
    fired, a few times over, until the automation is idle and `until()` is true: a run may reach
    its delay only after the first move. The clock must really move: on Linux the event loop's
    timer is frozen with it, and firing at an unmoved time never passes a pending delay. A later move
    can cross a quarter hour; the recovery check that starts then finds nothing to
    do in the tests that use this (the system is away, or already reachable).

    `fire_all` fires every pending timer, whatever its time. The startup tests need it: the start
    run's delay is scheduled while Home Assistant is starting, and on Linux it never fell due."""
    freezer = CLOCK["freezer"]
    for _ in range(8):
        if not _running(hass) and until():
            return
        freezer.tick(timedelta(minutes=minutes))
        async_fire_time_changed(hass, fire_all=fire_all)
        for _ in range(50):
            await asyncio.sleep(0)
    raise AssertionError("the automation did not finish")


async def _later(hass: HomeAssistant, minutes: float) -> None:
    # Let the state changes so far reach their listeners first, so that any delay they start
    # is already running when the clock moves on.
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=minutes))
    await hass.async_block_till_done()


async def test_alerts_once_offline_for_the_delay(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path)
    hass.states.async_set(PRESENCE, "not_home")
    await _later(hass, 9)
    assert calls.notify == []
    await _later(hass, 11)
    assert len(calls.notify) == 1
    assert "off the network" in calls.notify[0]["message"]


async def test_unreachable_while_on_the_network_also_alerts(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path)
    hass.states.async_set(ZONE, "unavailable", {"friendly_name": "Amplifier Zone"})
    await _later(hass, 11)
    assert len(calls.notify) == 1
    assert "cannot reach it" in calls.notify[0]["message"]


async def test_a_short_blip_sends_nothing(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path)
    hass.states.async_set(PRESENCE, "not_home")
    await _later(hass, 3)
    hass.states.async_set(PRESENCE, "home")
    await _later(hass, 12)
    assert calls.notify == []


async def test_says_when_it_is_back(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path, presence="not_home")
    # The outage is measured from the state's own timestamps, so give it a real 15-minute age.
    old = dt_util.utcnow() - timedelta(minutes=15)
    hass.states.async_set(PRESENCE, "not_home", force_update=True, timestamp=old.timestamp())
    hass.states.async_set(PRESENCE, "home")
    await hass.async_block_till_done()
    assert [c["title"] for c in calls.notify] == ["Amplifier Zone back"]


async def test_reloads_the_integration_when_back_but_unreachable(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path, presence="not_home", zone="unavailable")
    hass.states.async_set(PRESENCE, "home")
    await hass.async_block_till_done()
    # The run reloads, then waits three minutes for Music Assistant. Waiting for Home Assistant
    # to settle would sit out that pause in real time, so step the loop instead and then move
    # the clock past the pause.
    await _step(hass, 3, until=lambda: calls.reload)
    assert calls.reload == [{"entity_id": [ZONE]}]
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=7))
    await hass.async_block_till_done()


def _music_assistant(hass: HomeAssistant, players: dict[str, str]) -> None:
    """Music Assistant speakers, as integration_entities('music_assistant') finds them."""
    # integration_entities() first matches a config entry by title, and that is the route this
    # uses. A real Music Assistant entry is titled "Music Assistant", so real Home Assistant
    # takes its other route, the loaded entities of the music_assistant domain (checked live).
    entry = MockConfigEntry(domain="music_assistant", title="music_assistant")
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    for entity_id, name in players.items():
        registry.async_get_or_create("media_player", "music_assistant", entity_id,
                                     config_entry=entry, suggested_object_id=entity_id.split(".")[1])
        hass.states.async_set(entity_id, "idle", {"friendly_name": name})


async def test_rematches_a_speaker_that_came_back_under_a_new_id(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path, rematch=True, presence="not_home")
    _music_assistant(hass, {"media_player.upper_level_3": "Upper Level", "media_player.main_floor": "Main Floor"})
    hass.states.async_set("media_player.upper_level", "unavailable", {"friendly_name": "Upper Level"})
    hass.states.async_set(SPEAKERS, "2 speakers selected",
                          {"zones": ["media_player.main_floor", "media_player.upper_level"]})
    hass.states.async_set(PRESENCE, "home")
    await _later(hass, 3)
    assert calls.set_speakers == [{"entity_ids": ["media_player.main_floor", "media_player.upper_level_3"]}]


async def test_leaves_speakers_alone_when_the_name_is_ambiguous(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path, rematch=True, presence="not_home")
    _music_assistant(hass, {"media_player.upper_level_3": "Upper Level", "media_player.upper_level_4": "Upper Level"})
    hass.states.async_set("media_player.upper_level", "unavailable", {"friendly_name": "Upper Level"})
    hass.states.async_set(SPEAKERS, "1 speaker selected", {"zones": ["media_player.upper_level"]})
    hass.states.async_set(PRESENCE, "home")
    await _later(hass, 3)
    assert calls.set_speakers == []


async def test_rematching_is_off_by_default(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path, presence="not_home")
    _music_assistant(hass, {"media_player.upper_level_3": "Upper Level"})
    hass.states.async_set("media_player.upper_level", "unavailable", {"friendly_name": "Upper Level"})
    hass.states.async_set(SPEAKERS, "1 speaker selected", {"zones": ["media_player.upper_level"]})
    hass.states.async_set(PRESENCE, "home")
    await _later(hass, 3)
    assert calls.set_speakers == []


async def test_alerts_when_already_offline_at_startup(hass: HomeAssistant, tmp_path: Path) -> None:
    # The template trigger only sees the system going offline, so a start covers one that
    # already was.
    hass.set_state(CoreState.not_running)
    calls = await _setup(hass, tmp_path, presence="not_home")
    await _start(hass)
    await _step(hass, 11, until=lambda: calls.notify, fire_all=True)
    assert len(calls.notify) == 1
    assert calls.created and calls.created[0]["title"] == "Amplifier Zone offline"


async def test_no_alert_at_startup_when_it_comes_up_in_time(hass: HomeAssistant, tmp_path: Path) -> None:
    hass.set_state(CoreState.not_running)
    calls = await _setup(hass, tmp_path, zone="unavailable")
    await _start(hass)
    hass.states.async_set(ZONE, "idle", {"friendly_name": "Amplifier Zone"})
    await _step(hass, 11, fire_all=True)
    assert calls.notify == [] and calls.created == []


async def test_without_a_notify_action_only_the_notification_is_made(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path, notify="")
    hass.states.async_set(PRESENCE, "not_home")
    await _later(hass, 11)
    assert calls.notify == []
    assert len(calls.created) == 1


async def test_the_notification_clears_even_after_a_short_last_gap(hass: HomeAssistant, tmp_path: Path) -> None:
    # The outage was split: the last entity to recover was out for less than the alert delay.
    # The notification still clears; only the "back" message depends on that duration.
    calls = await _setup(hass, tmp_path)
    hass.states.async_set(ZONE, "unavailable", {"friendly_name": "Amplifier Zone"})
    await hass.async_block_till_done()
    hass.states.async_set(ZONE, "idle", {"friendly_name": "Amplifier Zone"})
    await hass.async_block_till_done()
    assert len(calls.dismissed) == 1
    assert calls.notify == []


async def test_a_speaker_without_a_name_is_left_alone(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path, rematch=True, presence="not_home")
    _music_assistant(hass, {"media_player.upper_level_3": "Upper Level"})
    hass.states.async_set("media_player.gone", "unavailable")
    hass.states.async_set(SPEAKERS, "1 speaker selected", {"zones": ["media_player.gone"]})
    hass.states.async_set(PRESENCE, "home")
    await _later(hass, 3)
    assert calls.set_speakers == []


async def _speakers_rejoin(hass: HomeAssistant, levels: dict[str, tuple[str, float]]) -> None:
    for entity_id, (state, level) in levels.items():
        hass.states.async_set(entity_id, state, {"volume_level": level})
    hass.states.async_set(SPEAKERS, f"{len(levels)} speakers selected", {"zones": list(levels)})
    hass.states.async_set(PRESENCE, "home")
    await _later(hass, 3)


async def test_raises_a_speaker_that_came_back_quiet(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path, presence="not_home", min_volume=80)
    await _speakers_rejoin(hass, {"media_player.main_floor": ("idle", 0.2),
                                  "media_player.upper_level": ("idle", 0.9)})
    assert len(calls.volume) == 1
    assert calls.volume[0]["entity_id"] == ["media_player.main_floor"]
    assert calls.volume[0]["volume_level"] == 0.8


async def test_leaves_a_playing_speaker_alone(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path, presence="not_home", min_volume=80)
    await _speakers_rejoin(hass, {"media_player.main_floor": ("playing", 0.2)})
    assert calls.volume == []


async def test_volume_is_left_alone_by_default(hass: HomeAssistant, tmp_path: Path) -> None:
    calls = await _setup(hass, tmp_path, presence="not_home")
    await _speakers_rejoin(hass, {"media_player.main_floor": ("idle", 0.2)})
    assert calls.volume == []
