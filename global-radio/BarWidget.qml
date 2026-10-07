import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "global-radio"

  property var player: ({ running: false, paused: false, volume: 70, title: "", station: null })
  property int pendingVolume: -1
  readonly property string helper: String(Qt.resolvedUrl("global_radio.py")).replace("file://", "")

  function refresh() {
    if (!statusProcess.running) {
      statusProcess.command = ["python3", helper, "status"]
      statusProcess.running = true
    }
  }

  function action(name, value) {
    if (actionProcess.running) return
    var command = ["python3", helper, "control", name]
    if (value !== undefined) command.push(String(value))
    actionProcess.command = command
    actionProcess.running = true
  }

  function changeVolume(delta) {
    var current = pendingVolume >= 0 ? pendingVolume : Number(player.volume || 70)
    pendingVolume = Math.max(0, Math.min(100, current + (delta > 0 ? 5 : -5)))
    if (!volumeDelay.running) volumeDelay.start()
    else volumeDelay.restart()
  }

  function apply(raw) {
    try {
      var value = JSON.parse(String(raw || "{}"))
      if (!value.error) player = value
    } catch (error) {}
  }

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  Timer { interval: 3000; repeat: true; running: true; onTriggered: root.refresh() }
  Timer { id: volumeDelay; interval: 100; onTriggered: { root.action("volume", root.pendingVolume); root.pendingVolume = -1 } }

  Process {
    id: statusProcess
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: root.apply(text) }
  }
  Process {
    id: actionProcess
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: root.apply(text) }
  }

  Component.onCompleted: refresh()

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰐹"
    active: Boolean(root.player.running) && !Boolean(root.player.paused)
    tooltipText: root.player.running
      ? (root.player.paused ? "Paused: " : "Playing: ") + (root.player.title || (root.player.station ? root.player.station.name : "Global Radio"))
        + "  ·  " + root.player.volume + "%"
      : "Open Global Radio"

    onPressed: function(mouseButton) {
      if (mouseButton === Qt.RightButton) root.action("stop")
      else if (mouseButton === Qt.MiddleButton) root.bar.run("omarchy-shell shell summon global-radio '{\"action\":\"random\"}'")
      else root.bar.run("omarchy-shell shell toggle global-radio '{}'")
    }
    onWheelMoved: function(delta) { root.changeVolume(delta) }
  }
}
