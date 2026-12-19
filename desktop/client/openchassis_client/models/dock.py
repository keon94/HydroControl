from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.curve_limits import CurveLimits
    from ..models.dock_defaults import DockDefaults
    from ..models.dock_pump_caution_type_0 import DockPumpCautionType0
    from ..models.dock_pump_volts_type_0 import DockPumpVoltsType0
    from ..models.fan_curve import FanCurve
    from ..models.light import Light
    from ..models.light_effect import LightEffect
    from ..models.notification import Notification
    from ..models.priming import Priming
    from ..models.pump_curve import PumpCurve
    from ..models.range_ import Range


T = TypeVar("T", bound="Dock")


@_attrs_define
class Dock:
    """The dock's link and, when it runs, the dock as last heard: present
    or not, its fan and pump, the curves in force (None: the system's),
    the light, the flow meter, the fill routine. Its writes can't be
    confirmed: they are what was asked (`verified` false).

        Attributes:
            ok (bool):
            running (bool):
            error (None | str | Unset):
            present (bool | None | Unset):
            held (bool | None | Unset):
            address (None | str | Unset):
            pinned (None | str | Unset):
            fan (int | None | Unset):
            pump (None | str | Unset):
            pump_modes (list[str] | None | Unset):
            pump_volts (DockPumpVoltsType0 | None | Unset):
            pump_off (None | str | Unset):
            pump_caution (DockPumpCautionType0 | None | Unset):
            fan_range (None | Range | Unset):
            fan_curve (FanCurve | None | Unset):
            pump_curve (None | PumpCurve | Unset):
            defaults (DockDefaults | None | Unset):
            limits (CurveLimits | None | Unset):
            temp_c (float | None | Unset):
            temp_error (None | str | Unset):
            uptime (float | None | Unset):
            last_error (None | str | Unset):
            last_notification (None | str | Unset):
            notifications (list[Notification] | None | Unset):
            flow (bool | None | Unset):
            flow_since (float | None | Unset):
            can_prime (bool | None | Unset):
            light (Light | None | Unset):
            light_effects (list[LightEffect] | None | Unset):
            unit (None | str | Unset):
            light_default (Light | None | Unset):
            priming (None | Priming | Unset):
            verified (bool | None | Unset):
    """

    ok: bool
    running: bool
    error: None | str | Unset = UNSET
    present: bool | None | Unset = UNSET
    held: bool | None | Unset = UNSET
    address: None | str | Unset = UNSET
    pinned: None | str | Unset = UNSET
    fan: int | None | Unset = UNSET
    pump: None | str | Unset = UNSET
    pump_modes: list[str] | None | Unset = UNSET
    pump_volts: DockPumpVoltsType0 | None | Unset = UNSET
    pump_off: None | str | Unset = UNSET
    pump_caution: DockPumpCautionType0 | None | Unset = UNSET
    fan_range: None | Range | Unset = UNSET
    fan_curve: FanCurve | None | Unset = UNSET
    pump_curve: None | PumpCurve | Unset = UNSET
    defaults: DockDefaults | None | Unset = UNSET
    limits: CurveLimits | None | Unset = UNSET
    temp_c: float | None | Unset = UNSET
    temp_error: None | str | Unset = UNSET
    uptime: float | None | Unset = UNSET
    last_error: None | str | Unset = UNSET
    last_notification: None | str | Unset = UNSET
    notifications: list[Notification] | None | Unset = UNSET
    flow: bool | None | Unset = UNSET
    flow_since: float | None | Unset = UNSET
    can_prime: bool | None | Unset = UNSET
    light: Light | None | Unset = UNSET
    light_effects: list[LightEffect] | None | Unset = UNSET
    unit: None | str | Unset = UNSET
    light_default: Light | None | Unset = UNSET
    priming: None | Priming | Unset = UNSET
    verified: bool | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.curve_limits import CurveLimits
        from ..models.dock_defaults import DockDefaults
        from ..models.dock_pump_caution_type_0 import DockPumpCautionType0
        from ..models.dock_pump_volts_type_0 import DockPumpVoltsType0
        from ..models.fan_curve import FanCurve
        from ..models.light import Light
        from ..models.priming import Priming
        from ..models.pump_curve import PumpCurve
        from ..models.range_ import Range

        ok = self.ok

        running = self.running

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        present: bool | None | Unset
        if isinstance(self.present, Unset):
            present = UNSET
        else:
            present = self.present

        held: bool | None | Unset
        if isinstance(self.held, Unset):
            held = UNSET
        else:
            held = self.held

        address: None | str | Unset
        if isinstance(self.address, Unset):
            address = UNSET
        else:
            address = self.address

        pinned: None | str | Unset
        if isinstance(self.pinned, Unset):
            pinned = UNSET
        else:
            pinned = self.pinned

        fan: int | None | Unset
        if isinstance(self.fan, Unset):
            fan = UNSET
        else:
            fan = self.fan

        pump: None | str | Unset
        if isinstance(self.pump, Unset):
            pump = UNSET
        else:
            pump = self.pump

        pump_modes: list[str] | None | Unset
        if isinstance(self.pump_modes, Unset):
            pump_modes = UNSET
        elif isinstance(self.pump_modes, list):
            pump_modes = self.pump_modes

        else:
            pump_modes = self.pump_modes

        pump_volts: dict[str, Any] | None | Unset
        if isinstance(self.pump_volts, Unset):
            pump_volts = UNSET
        elif isinstance(self.pump_volts, DockPumpVoltsType0):
            pump_volts = self.pump_volts.to_dict()
        else:
            pump_volts = self.pump_volts

        pump_off: None | str | Unset
        if isinstance(self.pump_off, Unset):
            pump_off = UNSET
        else:
            pump_off = self.pump_off

        pump_caution: dict[str, Any] | None | Unset
        if isinstance(self.pump_caution, Unset):
            pump_caution = UNSET
        elif isinstance(self.pump_caution, DockPumpCautionType0):
            pump_caution = self.pump_caution.to_dict()
        else:
            pump_caution = self.pump_caution

        fan_range: dict[str, Any] | None | Unset
        if isinstance(self.fan_range, Unset):
            fan_range = UNSET
        elif isinstance(self.fan_range, Range):
            fan_range = self.fan_range.to_dict()
        else:
            fan_range = self.fan_range

        fan_curve: dict[str, Any] | None | Unset
        if isinstance(self.fan_curve, Unset):
            fan_curve = UNSET
        elif isinstance(self.fan_curve, FanCurve):
            fan_curve = self.fan_curve.to_dict()
        else:
            fan_curve = self.fan_curve

        pump_curve: dict[str, Any] | None | Unset
        if isinstance(self.pump_curve, Unset):
            pump_curve = UNSET
        elif isinstance(self.pump_curve, PumpCurve):
            pump_curve = self.pump_curve.to_dict()
        else:
            pump_curve = self.pump_curve

        defaults: dict[str, Any] | None | Unset
        if isinstance(self.defaults, Unset):
            defaults = UNSET
        elif isinstance(self.defaults, DockDefaults):
            defaults = self.defaults.to_dict()
        else:
            defaults = self.defaults

        limits: dict[str, Any] | None | Unset
        if isinstance(self.limits, Unset):
            limits = UNSET
        elif isinstance(self.limits, CurveLimits):
            limits = self.limits.to_dict()
        else:
            limits = self.limits

        temp_c: float | None | Unset
        if isinstance(self.temp_c, Unset):
            temp_c = UNSET
        else:
            temp_c = self.temp_c

        temp_error: None | str | Unset
        if isinstance(self.temp_error, Unset):
            temp_error = UNSET
        else:
            temp_error = self.temp_error

        uptime: float | None | Unset
        if isinstance(self.uptime, Unset):
            uptime = UNSET
        else:
            uptime = self.uptime

        last_error: None | str | Unset
        if isinstance(self.last_error, Unset):
            last_error = UNSET
        else:
            last_error = self.last_error

        last_notification: None | str | Unset
        if isinstance(self.last_notification, Unset):
            last_notification = UNSET
        else:
            last_notification = self.last_notification

        notifications: list[dict[str, Any]] | None | Unset
        if isinstance(self.notifications, Unset):
            notifications = UNSET
        elif isinstance(self.notifications, list):
            notifications = []
            for notifications_type_0_item_data in self.notifications:
                notifications_type_0_item = notifications_type_0_item_data.to_dict()
                notifications.append(notifications_type_0_item)

        else:
            notifications = self.notifications

        flow: bool | None | Unset
        if isinstance(self.flow, Unset):
            flow = UNSET
        else:
            flow = self.flow

        flow_since: float | None | Unset
        if isinstance(self.flow_since, Unset):
            flow_since = UNSET
        else:
            flow_since = self.flow_since

        can_prime: bool | None | Unset
        if isinstance(self.can_prime, Unset):
            can_prime = UNSET
        else:
            can_prime = self.can_prime

        light: dict[str, Any] | None | Unset
        if isinstance(self.light, Unset):
            light = UNSET
        elif isinstance(self.light, Light):
            light = self.light.to_dict()
        else:
            light = self.light

        light_effects: list[dict[str, Any]] | None | Unset
        if isinstance(self.light_effects, Unset):
            light_effects = UNSET
        elif isinstance(self.light_effects, list):
            light_effects = []
            for light_effects_type_0_item_data in self.light_effects:
                light_effects_type_0_item = light_effects_type_0_item_data.to_dict()
                light_effects.append(light_effects_type_0_item)

        else:
            light_effects = self.light_effects

        unit: None | str | Unset
        if isinstance(self.unit, Unset):
            unit = UNSET
        else:
            unit = self.unit

        light_default: dict[str, Any] | None | Unset
        if isinstance(self.light_default, Unset):
            light_default = UNSET
        elif isinstance(self.light_default, Light):
            light_default = self.light_default.to_dict()
        else:
            light_default = self.light_default

        priming: dict[str, Any] | None | Unset
        if isinstance(self.priming, Unset):
            priming = UNSET
        elif isinstance(self.priming, Priming):
            priming = self.priming.to_dict()
        else:
            priming = self.priming

        verified: bool | None | Unset
        if isinstance(self.verified, Unset):
            verified = UNSET
        else:
            verified = self.verified

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ok": ok,
                "running": running,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error
        if present is not UNSET:
            field_dict["present"] = present
        if held is not UNSET:
            field_dict["held"] = held
        if address is not UNSET:
            field_dict["address"] = address
        if pinned is not UNSET:
            field_dict["pinned"] = pinned
        if fan is not UNSET:
            field_dict["fan"] = fan
        if pump is not UNSET:
            field_dict["pump"] = pump
        if pump_modes is not UNSET:
            field_dict["pump_modes"] = pump_modes
        if pump_volts is not UNSET:
            field_dict["pump_volts"] = pump_volts
        if pump_off is not UNSET:
            field_dict["pump_off"] = pump_off
        if pump_caution is not UNSET:
            field_dict["pump_caution"] = pump_caution
        if fan_range is not UNSET:
            field_dict["fan_range"] = fan_range
        if fan_curve is not UNSET:
            field_dict["fan_curve"] = fan_curve
        if pump_curve is not UNSET:
            field_dict["pump_curve"] = pump_curve
        if defaults is not UNSET:
            field_dict["defaults"] = defaults
        if limits is not UNSET:
            field_dict["limits"] = limits
        if temp_c is not UNSET:
            field_dict["temp_c"] = temp_c
        if temp_error is not UNSET:
            field_dict["temp_error"] = temp_error
        if uptime is not UNSET:
            field_dict["uptime"] = uptime
        if last_error is not UNSET:
            field_dict["last_error"] = last_error
        if last_notification is not UNSET:
            field_dict["last_notification"] = last_notification
        if notifications is not UNSET:
            field_dict["notifications"] = notifications
        if flow is not UNSET:
            field_dict["flow"] = flow
        if flow_since is not UNSET:
            field_dict["flow_since"] = flow_since
        if can_prime is not UNSET:
            field_dict["can_prime"] = can_prime
        if light is not UNSET:
            field_dict["light"] = light
        if light_effects is not UNSET:
            field_dict["light_effects"] = light_effects
        if unit is not UNSET:
            field_dict["unit"] = unit
        if light_default is not UNSET:
            field_dict["light_default"] = light_default
        if priming is not UNSET:
            field_dict["priming"] = priming
        if verified is not UNSET:
            field_dict["verified"] = verified

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.curve_limits import CurveLimits
        from ..models.dock_defaults import DockDefaults
        from ..models.dock_pump_caution_type_0 import DockPumpCautionType0
        from ..models.dock_pump_volts_type_0 import DockPumpVoltsType0
        from ..models.fan_curve import FanCurve
        from ..models.light import Light
        from ..models.light_effect import LightEffect
        from ..models.notification import Notification
        from ..models.priming import Priming
        from ..models.pump_curve import PumpCurve
        from ..models.range_ import Range

        d = dict(src_dict)
        ok = d.pop("ok")

        running = d.pop("running")

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_present(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        present = _parse_present(d.pop("present", UNSET))

        def _parse_held(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        held = _parse_held(d.pop("held", UNSET))

        def _parse_address(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        address = _parse_address(d.pop("address", UNSET))

        def _parse_pinned(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        pinned = _parse_pinned(d.pop("pinned", UNSET))

        def _parse_fan(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        fan = _parse_fan(d.pop("fan", UNSET))

        def _parse_pump(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        pump = _parse_pump(d.pop("pump", UNSET))

        def _parse_pump_modes(data: object) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                pump_modes_type_0 = cast(list[str], data)

                return pump_modes_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        pump_modes = _parse_pump_modes(d.pop("pump_modes", UNSET))

        def _parse_pump_volts(data: object) -> DockPumpVoltsType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                pump_volts_type_0 = DockPumpVoltsType0.from_dict(data)

                return pump_volts_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(DockPumpVoltsType0 | None | Unset, data)

        pump_volts = _parse_pump_volts(d.pop("pump_volts", UNSET))

        def _parse_pump_off(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        pump_off = _parse_pump_off(d.pop("pump_off", UNSET))

        def _parse_pump_caution(data: object) -> DockPumpCautionType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                pump_caution_type_0 = DockPumpCautionType0.from_dict(data)

                return pump_caution_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(DockPumpCautionType0 | None | Unset, data)

        pump_caution = _parse_pump_caution(d.pop("pump_caution", UNSET))

        def _parse_fan_range(data: object) -> None | Range | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                fan_range_type_0 = Range.from_dict(data)

                return fan_range_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Range | Unset, data)

        fan_range = _parse_fan_range(d.pop("fan_range", UNSET))

        def _parse_fan_curve(data: object) -> FanCurve | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                fan_curve_type_0 = FanCurve.from_dict(data)

                return fan_curve_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(FanCurve | None | Unset, data)

        fan_curve = _parse_fan_curve(d.pop("fan_curve", UNSET))

        def _parse_pump_curve(data: object) -> None | PumpCurve | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                pump_curve_type_0 = PumpCurve.from_dict(data)

                return pump_curve_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PumpCurve | Unset, data)

        pump_curve = _parse_pump_curve(d.pop("pump_curve", UNSET))

        def _parse_defaults(data: object) -> DockDefaults | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                defaults_type_0 = DockDefaults.from_dict(data)

                return defaults_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(DockDefaults | None | Unset, data)

        defaults = _parse_defaults(d.pop("defaults", UNSET))

        def _parse_limits(data: object) -> CurveLimits | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                limits_type_0 = CurveLimits.from_dict(data)

                return limits_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(CurveLimits | None | Unset, data)

        limits = _parse_limits(d.pop("limits", UNSET))

        def _parse_temp_c(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        temp_c = _parse_temp_c(d.pop("temp_c", UNSET))

        def _parse_temp_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        temp_error = _parse_temp_error(d.pop("temp_error", UNSET))

        def _parse_uptime(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        uptime = _parse_uptime(d.pop("uptime", UNSET))

        def _parse_last_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        last_error = _parse_last_error(d.pop("last_error", UNSET))

        def _parse_last_notification(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        last_notification = _parse_last_notification(d.pop("last_notification", UNSET))

        def _parse_notifications(data: object) -> list[Notification] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                notifications_type_0 = []
                _notifications_type_0 = data
                for notifications_type_0_item_data in _notifications_type_0:
                    notifications_type_0_item = Notification.from_dict(
                        notifications_type_0_item_data
                    )

                    notifications_type_0.append(notifications_type_0_item)

                return notifications_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[Notification] | None | Unset, data)

        notifications = _parse_notifications(d.pop("notifications", UNSET))

        def _parse_flow(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        flow = _parse_flow(d.pop("flow", UNSET))

        def _parse_flow_since(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        flow_since = _parse_flow_since(d.pop("flow_since", UNSET))

        def _parse_can_prime(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        can_prime = _parse_can_prime(d.pop("can_prime", UNSET))

        def _parse_light(data: object) -> Light | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                light_type_0 = Light.from_dict(data)

                return light_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(Light | None | Unset, data)

        light = _parse_light(d.pop("light", UNSET))

        def _parse_light_effects(data: object) -> list[LightEffect] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                light_effects_type_0 = []
                _light_effects_type_0 = data
                for light_effects_type_0_item_data in _light_effects_type_0:
                    light_effects_type_0_item = LightEffect.from_dict(
                        light_effects_type_0_item_data
                    )

                    light_effects_type_0.append(light_effects_type_0_item)

                return light_effects_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[LightEffect] | None | Unset, data)

        light_effects = _parse_light_effects(d.pop("light_effects", UNSET))

        def _parse_unit(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        unit = _parse_unit(d.pop("unit", UNSET))

        def _parse_light_default(data: object) -> Light | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                light_default_type_0 = Light.from_dict(data)

                return light_default_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(Light | None | Unset, data)

        light_default = _parse_light_default(d.pop("light_default", UNSET))

        def _parse_priming(data: object) -> None | Priming | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                priming_type_0 = Priming.from_dict(data)

                return priming_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Priming | Unset, data)

        priming = _parse_priming(d.pop("priming", UNSET))

        def _parse_verified(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        verified = _parse_verified(d.pop("verified", UNSET))

        dock = cls(
            ok=ok,
            running=running,
            error=error,
            present=present,
            held=held,
            address=address,
            pinned=pinned,
            fan=fan,
            pump=pump,
            pump_modes=pump_modes,
            pump_volts=pump_volts,
            pump_off=pump_off,
            pump_caution=pump_caution,
            fan_range=fan_range,
            fan_curve=fan_curve,
            pump_curve=pump_curve,
            defaults=defaults,
            limits=limits,
            temp_c=temp_c,
            temp_error=temp_error,
            uptime=uptime,
            last_error=last_error,
            last_notification=last_notification,
            notifications=notifications,
            flow=flow,
            flow_since=flow_since,
            can_prime=can_prime,
            light=light,
            light_effects=light_effects,
            unit=unit,
            light_default=light_default,
            priming=priming,
            verified=verified,
        )

        return dock
