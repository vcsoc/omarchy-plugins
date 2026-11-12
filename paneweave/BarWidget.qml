import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "paneweave"

  property var status: ({ connected: false, windows: 0, floating: 0, tiled: 0, modeLabel: "Checking…" })
  readonly property string helper: String(Qt.resolvedUrl("paneweave.py")).replace("file://", "")

  function injectPanel() {
    var target = panelLoader.item
    if (!target) return
    if ("bar" in target) target.bar = root.bar
    if ("settings" in target) target.settings = root.settings
    if ("anchorItem" in target) target.anchorItem = button
    if ("hostWidget" in target) target.hostWidget = root
  }

  function refresh() {
    if (statusProcess.running) return
    statusProcess.command = ["python3", helper, "status"]
    statusProcess.running = true
  }

  readonly property bool opened: panelLoader.item ? panelLoader.item.opened === true : false
  readonly property bool popoutSwitchClosing: panelLoader.item ? panelLoader.item.popoutSwitchClosing === true : false
  function open() { if (panelLoader.item) panelLoader.item.open() }
  function close() { if (panelLoader.item) panelLoader.item.close() }
  function togglePanel() { if (panelLoader.item) panelLoader.item.toggle() }
  function closeForPopoutSwitch() { if (panelLoader.item) panelLoader.item.closeForPopoutSwitch() }

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  onBarChanged: injectPanel()
  Component.onCompleted: refresh()

  Timer { interval: 5000; running: true; repeat: true; onTriggered: root.refresh() }

  Process {
    id: statusProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try { root.status = JSON.parse(String(text || "{}")) }
        catch (error) { console.warn("Paneweave: invalid status response") }
      }
    }
  }

  Loader {
    id: panelLoader
    active: true
    // Give changed nested QML a new component URL. Shell widget reloads can
    // otherwise retain an older Panel.qml in the shared QML engine cache.
    source: Qt.resolvedUrl("Panel.qml") + "?revision=" + (root.status.uiRevision || "initial")
    visible: false
    onLoaded: { root.injectPanel(); Qt.callLater(root.injectPanel) }
  }

  IpcHandler {
    target: "paneweave"
    function refresh(): void { root.refresh() }
    function open(): void { root.open() }
    function close(): void { root.close() }
    function show(): void { root.open() }
    function settings(): void {
      if (panelLoader.item) { panelLoader.item.settingsOpen = true; root.open() }
    }
    function hide(): void { root.close() }
    function toggle(): void { root.togglePanel() }
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰕰 " + root.status.windows
    tooltipText: root.status.connected
      ? "Paneweave · " + root.status.modeLabel + " · " + root.status.windows + " apps"
      : "Paneweave · Hyprland unavailable"
    horizontalMargin: 8.75
    verticalPadding: 8.75
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.MiddleButton) root.refresh()
      else root.togglePanel()
    }
  }
}
