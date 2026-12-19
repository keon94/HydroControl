"""Contains all the data models used in inputs/outputs"""

from .applied import Applied
from .apply import Apply
from .apply_run import ApplyRun
from .battery_lighting import BatteryLighting
from .battery_lighting_set import BatteryLightingSet
from .button import Button
from .change import Change
from .change_now_type_5 import ChangeNowType5
from .change_was_type_5 import ChangeWasType5
from .changed_event import ChangedEvent
from .changed_event_topics_item import ChangedEventTopicsItem
from .charge_estimate import ChargeEstimate
from .charge_estimate_choice import ChargeEstimateChoice
from .charge_estimate_set import ChargeEstimateSet
from .charge_mode import ChargeMode
from .check import Check
from .cooling import Cooling
from .coolings import Coolings
from .cpu_freq import CpuFreq
from .cpu_freq_group import CpuFreqGroup
from .cpu_freq_spec import CpuFreqSpec
from .cpu_power import CpuPower
from .cpu_power_spec import CpuPowerSpec
from .cpu_temp_limit import CpuTempLimit
from .cpu_temp_limit_spec import CpuTempLimitSpec
from .current import Current
from .current_cpu_power_w_type_0 import CurrentCpuPowerWType0
from .curve_limits import CurveLimits
from .device import Device
from .difference import Difference
from .difference_found_type_5 import DifferenceFoundType5
from .difference_intent_type_5 import DifferenceIntentType5
from .dock import Dock
from .dock_address import DockAddress
from .dock_defaults import DockDefaults
from .dock_edited import DockEdited
from .dock_profile import DockProfile
from .dock_profile_name import DockProfileName
from .dock_profile_rename import DockProfileRename
from .dock_profile_save import DockProfileSave
from .dock_profiles import DockProfiles
from .dock_pump_caution_type_0 import DockPumpCautionType0
from .dock_pump_volts_type_0 import DockPumpVoltsType0
from .done import Done
from .drift import Drift
from .drift_actual_type_5 import DriftActualType5
from .drift_desired_type_5 import DriftDesiredType5
from .effect import Effect
from .effect_applied import EffectApplied
from .events_hub import EventsHub
from .events_hub_watches import EventsHubWatches
from .failure import Failure
from .fan_cooling import FanCooling
from .fan_coolings import FanCoolings
from .fan_curve import FanCurve
from .fan_edited import FanEdited
from .fan_edited_by_cooling_type_0 import FanEditedByCoolingType0
from .fan_edited_curves_type_0 import FanEditedCurvesType0
from .fan_edited_presets import FanEditedPresets
from .fan_edited_presets_additional_property import FanEditedPresetsAdditionalProperty
from .fan_point import FanPoint
from .fan_profile import FanProfile
from .fan_profile_curves import FanProfileCurves
from .fan_profile_name import FanProfileName
from .fan_profile_rename import FanProfileRename
from .fan_profile_save import FanProfileSave
from .fan_profile_save_curves import FanProfileSaveCurves
from .fan_step import FanStep
from .fans import Fans
from .fans_by_cooling_type_0 import FansByCoolingType0
from .fans_curves_type_0 import FansCurvesType0
from .fans_presets import FansPresets
from .fans_presets_additional_property import FansPresetsAdditionalProperty
from .firmware import Firmware
from .firmware_ask import FirmwareAsk
from .found import Found
from .gate import Gate
from .gate_answer import GateAnswer
from .gate_answered import GateAnswered
from .gpu import Gpu
from .gpu_choice import GpuChoice
from .gpu_mode_info import GpuModeInfo
from .gpu_mode_set import GpuModeSet
from .gpu_power import GpuPower
from .gpu_power_spec import GpuPowerSpec
from .health import Health
from .icc import Icc
from .icc_fetched import IccFetched
from .interval import Interval
from .light import Light
from .light_effect import LightEffect
from .lightbar import Lightbar
from .lightbar_applied import LightbarApplied
from .lighting_effects_response_lighting_effects import (
    LightingEffectsResponseLightingEffects,
)
from .lighting_run import LightingRun
from .lock_choice import LockChoice
from .lock_choice_lock import LockChoiceLock
from .lock_defaults import LockDefaults
from .lock_set import LockSet
from .locks import Locks
from .log_event import LogEvent
from .machine_summary import MachineSummary
from .machine_summary_capabilities import MachineSummaryCapabilities
from .machine_summary_unavailable import MachineSummaryUnavailable
from .mode_choice import ModeChoice
from .model_summary import ModelSummary
from .monitoring import Monitoring
from .monitoring_choice import MonitoringChoice
from .monitoring_set import MonitoringSet
from .native_applied import NativeApplied
from .native_choice import NativeChoice
from .native_mode import NativeMode
from .native_mode_cpu_power_w_type_0 import NativeModeCpuPowerWType0
from .notification import Notification
from .on_power import OnPower
from .panel import Panel
from .per_key import PerKey
from .per_key_applied import PerKeyApplied
from .per_key_colors import PerKeyColors
from .power import Power
from .power_limit import PowerLimit
from .power_saver import PowerSaver
from .power_saver_set import PowerSaverSet
from .preset_applied import PresetApplied
from .preset_choice import PresetChoice
from .preset_choice_via import PresetChoiceVia
from .preset_edited import PresetEdited
from .preset_id import PresetId
from .preset_info import PresetInfo
from .preset_info_cooling import PresetInfoCooling
from .preset_info_cpu_power_w_type_0 import PresetInfoCpuPowerWType0
from .preset_listing import PresetListing
from .preset_listing_tools import PresetListingTools
from .preset_on_power import PresetOnPower
from .preset_rename import PresetRename
from .preset_save import PresetSave
from .preset_save_cpu_power_w_type_0 import PresetSaveCpuPowerWType0
from .preset_save_variants_type_0 import PresetSaveVariantsType0
from .preset_settings import PresetSettings
from .preset_settings_cpu_power_w_type_0 import PresetSettingsCpuPowerWType0
from .preset_variant import PresetVariant
from .preset_variant_cpu_power_w_type_0 import PresetVariantCpuPowerWType0
from .prime import Prime
from .priming import Priming
from .pump_curve import PumpCurve
from .pump_step import PumpStep
from .range_ import Range
from .repaired import Repaired
from .rgb_status import RgbStatus
from .risk import Risk
from .rtx import Rtx
from .running import Running
from .saver_run import SaverRun
from .service import Service
from .service_watches_type_0 import ServiceWatchesType0
from .settings import Settings
from .settings_cpu_power_w_type_0 import SettingsCpuPowerWType0
from .settings_preset_active_type_0 import SettingsPresetActiveType0
from .settings_toggles_type_0 import SettingsTogglesType0
from .stat_info import StatInfo
from .stat_row import StatRow
from .state import State
from .state_cpu_power_w_type_0 import StateCpuPowerWType0
from .state_reply import StateReply
from .state_reply_drift import StateReplyDrift
from .state_toggles_type_0 import StateTogglesType0
from .stats import Stats
from .stats_catalog import StatsCatalog
from .stats_event import StatsEvent
from .status import Status
from .stored_profile import StoredProfile
from .system_services_response_system_services import (
    SystemServicesResponseSystemServices,
)
from .telemetry import Telemetry
from .telemetry_event import TelemetryEvent
from .telemetry_sensors_type_0 import TelemetrySensorsType0
from .toggle_info import ToggleInfo
from .tool_run import ToolRun
from .tool_runs import ToolRuns
from .tool_runs_runs import ToolRunsRuns
from .tool_use import ToolUse
from .versions import Versions
from .watch import Watch
from .watcher import Watcher

__all__ = (
    "Applied",
    "Apply",
    "ApplyRun",
    "BatteryLighting",
    "BatteryLightingSet",
    "Button",
    "Change",
    "ChangeNowType5",
    "ChangeWasType5",
    "ChangedEvent",
    "ChangedEventTopicsItem",
    "ChargeEstimate",
    "ChargeEstimateChoice",
    "ChargeEstimateSet",
    "ChargeMode",
    "Check",
    "Cooling",
    "Coolings",
    "CpuFreq",
    "CpuFreqGroup",
    "CpuFreqSpec",
    "CpuPower",
    "CpuPowerSpec",
    "CpuTempLimit",
    "CpuTempLimitSpec",
    "Current",
    "CurrentCpuPowerWType0",
    "CurveLimits",
    "Device",
    "Difference",
    "DifferenceFoundType5",
    "DifferenceIntentType5",
    "Dock",
    "DockAddress",
    "DockDefaults",
    "DockEdited",
    "DockProfile",
    "DockProfileName",
    "DockProfileRename",
    "DockProfileSave",
    "DockProfiles",
    "DockPumpCautionType0",
    "DockPumpVoltsType0",
    "Done",
    "Drift",
    "DriftActualType5",
    "DriftDesiredType5",
    "Effect",
    "EffectApplied",
    "EventsHub",
    "EventsHubWatches",
    "Failure",
    "FanCooling",
    "FanCoolings",
    "FanCurve",
    "FanEdited",
    "FanEditedByCoolingType0",
    "FanEditedCurvesType0",
    "FanEditedPresets",
    "FanEditedPresetsAdditionalProperty",
    "FanPoint",
    "FanProfile",
    "FanProfileCurves",
    "FanProfileName",
    "FanProfileRename",
    "FanProfileSave",
    "FanProfileSaveCurves",
    "FanStep",
    "Fans",
    "FansByCoolingType0",
    "FansCurvesType0",
    "FansPresets",
    "FansPresetsAdditionalProperty",
    "Firmware",
    "FirmwareAsk",
    "Found",
    "Gate",
    "GateAnswer",
    "GateAnswered",
    "Gpu",
    "GpuChoice",
    "GpuModeInfo",
    "GpuModeSet",
    "GpuPower",
    "GpuPowerSpec",
    "Health",
    "Icc",
    "IccFetched",
    "Interval",
    "Light",
    "LightEffect",
    "Lightbar",
    "LightbarApplied",
    "LightingEffectsResponseLightingEffects",
    "LightingRun",
    "LockChoice",
    "LockChoiceLock",
    "LockDefaults",
    "LockSet",
    "Locks",
    "LogEvent",
    "MachineSummary",
    "MachineSummaryCapabilities",
    "MachineSummaryUnavailable",
    "ModeChoice",
    "ModelSummary",
    "Monitoring",
    "MonitoringChoice",
    "MonitoringSet",
    "NativeApplied",
    "NativeChoice",
    "NativeMode",
    "NativeModeCpuPowerWType0",
    "Notification",
    "OnPower",
    "Panel",
    "PerKey",
    "PerKeyApplied",
    "PerKeyColors",
    "Power",
    "PowerLimit",
    "PowerSaver",
    "PowerSaverSet",
    "PresetApplied",
    "PresetChoice",
    "PresetChoiceVia",
    "PresetEdited",
    "PresetId",
    "PresetInfo",
    "PresetInfoCooling",
    "PresetInfoCpuPowerWType0",
    "PresetListing",
    "PresetListingTools",
    "PresetOnPower",
    "PresetRename",
    "PresetSave",
    "PresetSaveCpuPowerWType0",
    "PresetSaveVariantsType0",
    "PresetSettings",
    "PresetSettingsCpuPowerWType0",
    "PresetVariant",
    "PresetVariantCpuPowerWType0",
    "Prime",
    "Priming",
    "PumpCurve",
    "PumpStep",
    "Range",
    "Repaired",
    "RgbStatus",
    "Risk",
    "Rtx",
    "Running",
    "SaverRun",
    "Service",
    "ServiceWatchesType0",
    "Settings",
    "SettingsCpuPowerWType0",
    "SettingsPresetActiveType0",
    "SettingsTogglesType0",
    "StatInfo",
    "StatRow",
    "State",
    "StateCpuPowerWType0",
    "StateReply",
    "StateReplyDrift",
    "StateTogglesType0",
    "Stats",
    "StatsCatalog",
    "StatsEvent",
    "Status",
    "StoredProfile",
    "SystemServicesResponseSystemServices",
    "Telemetry",
    "TelemetryEvent",
    "TelemetrySensorsType0",
    "ToggleInfo",
    "ToolRun",
    "ToolRuns",
    "ToolRunsRuns",
    "ToolUse",
    "Versions",
    "Watch",
    "Watcher",
)
