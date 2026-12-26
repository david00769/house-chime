"""Minimal Home Assistant test stubs for config-flow unit tests."""

from __future__ import annotations

import sys
import types
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _install_homeassistant_stubs() -> None:
    if "homeassistant" in sys.modules:
        return

    homeassistant = types.ModuleType("homeassistant")
    config_entries = types.ModuleType("homeassistant.config_entries")
    components = types.ModuleType("homeassistant.components")
    sensor_component = types.ModuleType("homeassistant.components.sensor")
    binary_sensor_component = types.ModuleType("homeassistant.components.binary_sensor")
    switch_component = types.ModuleType("homeassistant.components.switch")
    core = types.ModuleType("homeassistant.core")
    const = types.ModuleType("homeassistant.const")
    helpers = types.ModuleType("homeassistant.helpers")
    config_validation = types.ModuleType("homeassistant.helpers.config_validation")
    dispatcher = types.ModuleType("homeassistant.helpers.dispatcher")
    event_helper = types.ModuleType("homeassistant.helpers.event")
    selector = types.ModuleType("homeassistant.helpers.selector")

    class ConfigFlow:
        VERSION = 1

        def __init_subclass__(cls, **kwargs: Any) -> None:
            super().__init_subclass__()

        def async_show_form(self, *, step_id: str, data_schema=None, description_placeholders=None, errors=None):
            return {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "description_placeholders": description_placeholders or {},
                "errors": errors or {},
            }

        def async_create_entry(self, *, title: str, data: dict[str, Any]):
            return {"type": "create_entry", "title": title, "data": data}

    class OptionsFlow:
        def async_show_menu(self, *, step_id: str, menu_options: list[str]):
            return {"type": "menu", "step_id": step_id, "menu_options": menu_options}

        def async_show_form(self, *, step_id: str, data_schema=None, description_placeholders=None, errors=None):
            return {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "description_placeholders": description_placeholders or {},
                "errors": errors or {},
            }

        def async_create_entry(self, *, title: str, data: dict[str, Any]):
            return {"type": "create_entry", "title": title, "data": data}

    class ConfigEntry:
        pass

    @dataclass
    class SelectOptionDict(dict):
        value: str
        label: str

        def __post_init__(self) -> None:
            dict.__init__(self, value=self.value, label=self.label)

    class SelectSelectorMode:
        DROPDOWN = "dropdown"

    class SelectSelectorConfig:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs

    class SelectSelector:
        def __init__(self, config: SelectSelectorConfig) -> None:
            self.config = config

        def __call__(self, value: Any) -> Any:
            return value

    class NumberSelectorMode:
        BOX = "box"
        SLIDER = "slider"

    class NumberSelectorConfig:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs

    class NumberSelector:
        def __init__(self, config: NumberSelectorConfig) -> None:
            self.config = config

        def __call__(self, value: Any) -> Any:
            return value

    class EntitySelectorConfig:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs

    class EntitySelector:
        def __init__(self, config: EntitySelectorConfig) -> None:
            self.config = config

        def __call__(self, value: Any) -> Any:
            return value

    class MediaSelectorConfig:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs

    class MediaSelector:
        def __init__(self, config: MediaSelectorConfig | None = None) -> None:
            self.config = config

        def __call__(self, value: Any) -> Any:
            return value

    class EntityBase:
        def async_on_remove(self, remove_callback):
            self._remove_callback = remove_callback

        def async_write_ha_state(self) -> None:
            return None

    class SensorEntity(EntityBase):
        pass

    class RestoreSensor(SensorEntity):
        async def async_get_last_state(self):
            return None

        async def async_get_last_sensor_data(self):
            return None

    class SensorDeviceClass:
        TIMESTAMP = "timestamp"

    class BinarySensorEntity(EntityBase):
        pass

    class SwitchEntity(EntityBase):
        pass

    class HomeAssistant:
        pass

    class SupportsResponse:
        OPTIONAL = "optional"

    class EntityCategory:
        DIAGNOSTIC = "diagnostic"

    def callback(func):
        return func

    def async_dispatcher_connect(*args: Any, **kwargs: Any):
        return lambda: None

    def async_dispatcher_send(*args: Any, **kwargs: Any):
        return None

    def async_call_later(*args: Any, **kwargs: Any):
        return lambda: None

    def async_track_state_change_event(*args: Any, **kwargs: Any):
        return lambda: None

    def entity_ids(value: Any) -> list[str]:
        if isinstance(value, str):
            return [value]
        return list(value)

    def entity_id(value: Any) -> str:
        return str(value)

    config_entries.ConfigFlow = ConfigFlow
    config_entries.OptionsFlow = OptionsFlow
    config_entries.ConfigEntry = ConfigEntry
    const.CONF_NAME = "name"
    const.EntityCategory = EntityCategory
    selector.SelectOptionDict = SelectOptionDict
    selector.SelectSelectorMode = SelectSelectorMode
    selector.SelectSelectorConfig = SelectSelectorConfig
    selector.SelectSelector = SelectSelector
    selector.NumberSelectorMode = NumberSelectorMode
    selector.NumberSelectorConfig = NumberSelectorConfig
    selector.NumberSelector = NumberSelector
    selector.EntitySelectorConfig = EntitySelectorConfig
    selector.EntitySelector = EntitySelector
    selector.MediaSelectorConfig = MediaSelectorConfig
    selector.MediaSelector = MediaSelector
    sensor_component.SensorEntity = SensorEntity
    sensor_component.RestoreSensor = RestoreSensor
    sensor_component.SensorDeviceClass = SensorDeviceClass
    binary_sensor_component.BinarySensorEntity = BinarySensorEntity
    switch_component.SwitchEntity = SwitchEntity
    core.HomeAssistant = HomeAssistant
    core.SupportsResponse = SupportsResponse
    core.callback = callback
    config_validation.string = str
    config_validation.boolean = bool
    config_validation.entity_id = entity_id
    config_validation.entity_ids = entity_ids
    dispatcher.async_dispatcher_connect = async_dispatcher_connect
    dispatcher.async_dispatcher_send = async_dispatcher_send
    event_helper.async_call_later = async_call_later
    event_helper.async_track_state_change_event = async_track_state_change_event
    helpers.config_validation = config_validation
    components.sensor = sensor_component
    components.binary_sensor = binary_sensor_component
    helpers.dispatcher = dispatcher
    helpers.event = event_helper
    helpers.selector = selector
    homeassistant.config_entries = config_entries
    homeassistant.components = components
    homeassistant.const = const
    homeassistant.helpers = helpers

    util = types.ModuleType("homeassistant.util")
    dt_util = types.ModuleType("homeassistant.util.dt")
    dt_util.utcnow = lambda: datetime.now(timezone.utc)
    dt_util.now = lambda: datetime.now().astimezone()
    util.dt = dt_util
    homeassistant.util = util
    sys.modules["homeassistant.util"] = util
    sys.modules["homeassistant.util.dt"] = dt_util

    sys.modules["homeassistant"] = homeassistant
    sys.modules["homeassistant.config_entries"] = config_entries
    sys.modules["homeassistant.components"] = components
    sys.modules["homeassistant.components.sensor"] = sensor_component
    sys.modules["homeassistant.components.binary_sensor"] = binary_sensor_component
    sys.modules["homeassistant.components.switch"] = switch_component
    ha_component = types.ModuleType("homeassistant.components.homeassistant")
    exposed_entities = types.ModuleType("homeassistant.components.homeassistant.exposed_entities")
    exposed_entities.async_get_entity_settings = lambda hass, entity_id: {}
    exposed_entities.async_listen_entity_updates = lambda hass, assistant, listener: lambda: None
    exceptions = types.ModuleType("homeassistant.exceptions")
    exceptions.HomeAssistantError = type("HomeAssistantError", (Exception,), {})
    sys.modules["homeassistant.components.homeassistant"] = ha_component
    sys.modules["homeassistant.components.homeassistant.exposed_entities"] = exposed_entities
    sys.modules["homeassistant.exceptions"] = exceptions
    sys.modules["homeassistant.core"] = core
    sys.modules["homeassistant.const"] = const
    sys.modules["homeassistant.helpers"] = helpers
    sys.modules["homeassistant.helpers.config_validation"] = config_validation
    sys.modules["homeassistant.helpers.dispatcher"] = dispatcher
    sys.modules["homeassistant.helpers.event"] = event_helper
    sys.modules["homeassistant.helpers.selector"] = selector


_install_homeassistant_stubs()


@dataclass
class FakeState:
    entity_id: str
    state: str
    name: str | None = None
    extra_attributes: dict[str, Any] | None = None

    @property
    def attributes(self) -> dict[str, Any]:
        attributes = dict(self.extra_attributes or {})
        if self.name:
            attributes["friendly_name"] = self.name
        return attributes


class FakeStates:
    def __init__(self, states: list[FakeState]) -> None:
        self._states = states

    def async_all(self) -> list[FakeState]:
        return list(self._states)


def make_fake_hass(states: list[FakeState]):
    return SimpleNamespace(states=FakeStates(states))
