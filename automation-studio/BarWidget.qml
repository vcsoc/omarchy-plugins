import QtQuick
import Quickshell
import qs.Ui
BarWidget {
  id: root
  moduleName: "automation-studio"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "Automation Studio"
    tooltipText: "Open Automation Studio"
    onPressed: Quickshell.execDetached(["omarchy-shell", "shell", "toggle", "automation-studio", "{}"])
  }
}
