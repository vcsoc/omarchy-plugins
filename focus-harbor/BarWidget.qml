import QtQuick
import Quickshell
import qs.Ui
BarWidget {
  id: root
  moduleName: "focus-harbor"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "Focus Harbor"
    tooltipText: "Open Focus Harbor"
    onPressed: Quickshell.execDetached(["omarchy-shell", "shell", "toggle", "focus-harbor", "{}"])
  }
}
