import QtQuick
import Quickshell
import qs.Ui
BarWidget {
  id: root
  moduleName: "screen-atlas"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "Screen Atlas"
    tooltipText: "Open Screen Atlas"
    onPressed: Quickshell.execDetached(["omarchy-shell", "shell", "toggle", "screen-atlas", "{}"])
  }
}
