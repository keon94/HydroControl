import QtQuick
import qs.Common
import qs.Modules.Plugins

PluginSettings {
    id: root
    pluginId: "hydroControl"

    SelectionSetting {
        settingKey: "pillMetric"
        label: "Bar reading"
        description: "What the bar shows. It turns amber above 78 °C and red above 88 °C."
        options: [
            { label: "CPU temperature", value: "cpu" },
            { label: "CPU package power", value: "power" },
            { label: "Both", value: "both" }
        ]
        defaultValue: "cpu"
    }
}
