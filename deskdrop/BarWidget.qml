import QtQuick
import Quickshell
import qs.Ui
BarWidget {
  id: root
  moduleName: "deskdrop"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "DeskDrop"
    tooltipText: "Open DeskDrop"
    onPressed: Quickshell.execDetached(["omarchy-shell", "shell", "toggle", "deskdrop", "{}"])
  }
}
