import QtQuick
import Quickshell
import qs.Ui
BarWidget {
  id: root
  moduleName: "syobs"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "SyObs"
    tooltipText: "Open SyObs"
    onPressed: Quickshell.execDetached(["omarchy-shell", "shell", "toggle", "syobs", "{}"])
  }
}
