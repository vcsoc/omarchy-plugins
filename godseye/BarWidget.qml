import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "godseye"

  property bool serverRunning: false
  readonly property string helper: String(Qt.resolvedUrl("godseye.py")).replace("file://", "")

  function refresh() {
    if (!statusProcess.running) {
      statusProcess.command = ["python3", helper, "status"]
      statusProcess.running = true
    }
  }

  function stopServer() {
    if (!controlProcess.running) {
      controlProcess.command = ["python3", helper, "stop"]
      controlProcess.running = true
    }
  }

  function apply(raw) {
    try {
      var result = JSON.parse(String(raw || "{}"))
      serverRunning = result.running === true
    } catch (error) {
      serverRunning = false
    }
  }

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  Timer { interval: 5000; repeat: true; running: true; onTriggered: root.refresh() }
  Component.onCompleted: refresh()

  Process {
    id: statusProcess
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: root.apply(text) }
  }
  Process {
    id: controlProcess
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: root.apply(text) }
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰆩"
    active: root.serverRunning
    tooltipText: root.serverRunning
      ? "Open Godseye · right-click to stop its local server"
      : "Open Godseye"
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.RightButton) root.stopServer()
      else root.bar.run("omarchy-shell shell toggle godseye '{}'")
    }
  }
}
