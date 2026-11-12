import QtQuick
import Quickshell
import qs.Ui
BarWidget {
  id: root
  moduleName: "theme-workshop"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "Theme Workshop"
    tooltipText: "Open Theme Workshop"
    onPressed: Quickshell.execDetached(["omarchy-shell", "shell", "toggle", "theme-workshop", "{}"])
  }
}
