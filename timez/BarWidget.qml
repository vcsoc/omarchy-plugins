import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "timez"

  readonly property string defaultZones: "[{\"timezone\":\"America/New_York\",\"label\":\"New York\",\"emoji\":\"🗽\"},{\"timezone\":\"Europe/London\",\"label\":\"London\",\"emoji\":\"🇬🇧\"},{\"timezone\":\"Asia/Tokyo\",\"label\":\"Tokyo\",\"emoji\":\"🇯🇵\"}]"
  readonly property string zonesJson: String(setting("zones", defaultZones))
  readonly property string timeFormat: String(setting("timeFormat", "auto"))
  readonly property bool showLabels: setting("showLabels", true) === true
  property var snapshot: []
  property bool refreshQueued: false

  function uses24HourTime() {
    if (timeFormat === "24h") return true
    if (timeFormat === "12h") return false
    var pattern = Qt.locale().timeFormat(Locale.ShortFormat)
    return pattern.indexOf("AP") === -1 && pattern.indexOf("ap") === -1 && pattern.indexOf("a") === -1
  }

  function pad(value) { return value < 10 ? "0" + value : String(value) }

  function clockText(zone) {
    if (!zone.valid) return "—"
    if (uses24HourTime()) return pad(zone.hour) + ":" + pad(zone.minute)
    var hour = zone.hour % 12 || 12
    return hour + ":" + pad(zone.minute) + (zone.hour < 12 ? " AM" : " PM")
  }

  function barText() {
    var parts = []
    for (var i = 0; i < snapshot.length; i++) {
      var zone = snapshot[i]
      var prefix = (zone.emoji ? zone.emoji + " " : "") + (showLabels ? zone.label + " " : "")
      parts.push(prefix + clockText(zone))
    }
    return parts.length ? parts.join("   ") : "󰥔 Timez"
  }

  function tooltip() {
    var parts = []
    for (var i = 0; i < snapshot.length; i++)
      parts.push(snapshot[i].label + ": " + clockText(snapshot[i]))
    return parts.join("\n")
  }

  function refresh() {
    if (snapshotProcess.running) {
      refreshQueued = true
      return
    }
    snapshotProcess.command = ["python3", String(Qt.resolvedUrl("timez.py")).replace("file://", ""), "0", zonesJson]
    snapshotProcess.running = true
  }

  function updateZones(zones) {
    var entry = { id: root.moduleName }
    for (var key in root.settings) if (key !== "id") entry[key] = root.settings[key]
    entry.zones = JSON.stringify(zones)
    root.settings = entry
    if (root.bar && root.bar.shell && typeof root.bar.shell.updateEntryInline === "function")
      root.bar.shell.updateEntryInline(root.moduleName, entry)
  }

  function injectPanel() {
    var target = panelLoader.item
    if (!target) return
    if ("bar" in target) target.bar = root.bar
    if ("settings" in target) target.settings = root.settings
    if ("anchorItem" in target) target.anchorItem = button
    if ("hostWidget" in target) target.hostWidget = root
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
  onSettingsChanged: {
    injectPanel()
    refresh()
  }
  Component.onCompleted: refresh()

  SystemClock {
    precision: SystemClock.Minutes
    onDateChanged: root.refresh()
  }

  Process {
    id: snapshotProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var response = JSON.parse(String(text || "{}"))
          root.snapshot = response.zones || []
        } catch (error) {
          console.warn("Timez: could not parse clock snapshot: " + error)
        }
      }
    }
    onExited: function(exitCode) {
      if (root.refreshQueued) {
        root.refreshQueued = false
        Qt.callLater(root.refresh)
      }
    }
  }

  Loader {
    id: panelLoader
    active: true
    source: Qt.resolvedUrl("Panel.qml")
    visible: false
    onLoaded: {
      root.injectPanel()
      Qt.callLater(root.injectPanel)
    }
  }

  IpcHandler {
    target: "timez"
    function refresh(): void { root.broadcast("refresh") }
    function open(): void { root.open() }
    function close(): void { root.close() }
    function show(): void { root.open() }
    function hide(): void { root.close() }
    function toggle(): void { root.togglePanel() }
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: root.barText()
    tooltipText: root.tooltip()
    horizontalMargin: 8.75
    verticalPadding: 8.75
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.MiddleButton) root.refresh()
      else root.togglePanel()
    }
  }
}
