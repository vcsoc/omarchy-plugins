import QtQuick
import Quickshell
import qs.Ui
BarWidget {
  id: root
  moduleName: "recall-lens"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "Recall Lens"
    tooltipText: "Open Recall Lens"
    onPressed: Quickshell.execDetached(["omarchy-shell", "shell", "toggle", "recall-lens", "{}"])
  }
}
