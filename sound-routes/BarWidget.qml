import QtQuick
import Quickshell
import qs.Ui
BarWidget {
  id: root
  moduleName: "sound-routes"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "Sound Routes"
    tooltipText: "Open Sound Routes"
    onPressed: Quickshell.execDetached(["omarchy-shell", "shell", "toggle", "sound-routes", "{}"])
  }
}
