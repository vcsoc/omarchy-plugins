import QtQuick
import Quickshell.Io
import qs.Commons
import qs.Ui

Panel {
  id: root
  moduleName: "timez"
  ipcTarget: "timez"
  manageIpc: false

  property var anchorItem: null
  property var hostWidget: null
  readonly property var barIdentity: hostWidget || root
  readonly property string defaultZones: "[{\"timezone\":\"America/New_York\",\"label\":\"New York\",\"emoji\":\"🗽\"},{\"timezone\":\"Europe/London\",\"label\":\"London\",\"emoji\":\"🇬🇧\"},{\"timezone\":\"Asia/Tokyo\",\"label\":\"Tokyo\",\"emoji\":\"🇯🇵\"}]"
  readonly property string zonesJson: String(setting("zones", defaultZones))
  readonly property string timeFormat: String(setting("timeFormat", "auto"))
  readonly property color foreground: bar ? bar.foreground : Color.foreground
  readonly property string fontFamily: bar ? bar.fontFamily : Style.font.family

  property int travelHours: 0
  property var snapshot: []
  property bool refreshQueued: false
  property bool editingZone: false
  property var citySuggestions: []
  property int citySuggestionIndex: 0
  property string cityPendingQuery: ""
  property string cityActiveQuery: ""
  property bool applyingCitySuggestion: false

  function configuredZones() {
    try {
      var parsed = JSON.parse(zonesJson)
      return Array.isArray(parsed) ? parsed : []
    } catch (error) {
      return []
    }
  }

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

  function dayMarker(zone) {
    if (!zone.valid || zone.dayDelta === 0) return ""
    return zone.dayDelta > 0 ? "+" + zone.dayDelta : String(zone.dayDelta).replace("-", "−")
  }

  function utcOffset(zone) {
    if (!zone.valid) return zone.error || "Unknown time zone"
    var minutes = Number(zone.utcOffsetMinutes || 0)
    var sign = minutes >= 0 ? "+" : "−"
    minutes = Math.abs(minutes)
    return "UTC" + sign + Math.floor(minutes / 60) + (minutes % 60 ? ":" + pad(minutes % 60) : "") + "  ·  " + zone.abbreviation
  }

  function travelLabel() {
    if (travelHours === 0) return "Now"
    return travelHours > 0 ? "+" + travelHours + "h" : "−" + Math.abs(travelHours) + "h"
  }

  function refresh() {
    if (snapshotProcess.running) {
      refreshQueued = true
      return
    }
    snapshotProcess.command = ["python3", String(Qt.resolvedUrl("timez.py")).replace("file://", ""), String(travelHours), zonesJson]
    snapshotProcess.running = true
  }

  function persistZones(zones) {
    if (hostWidget && typeof hostWidget.updateZones === "function") hostWidget.updateZones(zones)
  }

  function requestCities() {
    if (!editingZone || applyingCitySuggestion) return
    var query = timezoneField.text.trim()
    if (!query) {
      citySuggestions = []
      citySuggestionIndex = 0
      return
    }
    cityPendingQuery = query
    if (!citySearchProcess.running) startCitySearch()
  }

  function startCitySearch() {
    cityActiveQuery = cityPendingQuery
    citySearchProcess.command = ["python3", String(Qt.resolvedUrl("timez.py")).replace("file://", ""), "cities", cityActiveQuery]
    citySearchProcess.running = true
  }

  function chooseCity(suggestion) {
    if (!suggestion) return
    applyingCitySuggestion = true
    timezoneField.text = suggestion.timezone
    if (!labelField.text.trim()) labelField.text = suggestion.city
    citySuggestions = []
    citySuggestionIndex = 0
    applyingCitySuggestion = false
    labelField.forceActiveFocus()
  }

  function addZone() {
    var timezone = timezoneField.text.trim()
    if (!timezone) return
    var parts = timezone.split("/")
    var fallbackLabel = parts[parts.length - 1].replace(/_/g, " ")
    var zones = configuredZones().slice()
    zones.push({
      timezone: timezone,
      label: labelField.text.trim() || fallbackLabel,
      emoji: emojiField.text.trim()
    })
    persistZones(zones)
    cancelAdd()
  }

  function removeZone(index) {
    var zones = configuredZones().slice()
    if (index >= 0 && index < zones.length) zones.splice(index, 1)
    persistZones(zones)
  }

  function beginAdd() {
    editingZone = true
    citySuggestions = []
    citySuggestionIndex = 0
    Qt.callLater(function() {
      timezoneField.text = ""
      labelField.text = ""
      emojiField.text = ""
      timezoneField.forceActiveFocus()
    })
  }

  function cancelAdd() {
    editingZone = false
    citySuggestions = []
    citySearchDebounce.stop()
    Qt.callLater(function() { keyCatcher.forceActiveFocus() })
  }

  function setCenterHoverRevealSuppressed(value) {
    // PluginBarApi exposes a read-only property and a setter method.
    // Cosmetic bar cleanup must never prevent releasing the input overlay.
    try {
      if (root.bar && typeof root.bar.setCenterHoverRevealSuppressed === "function")
        root.bar.setCenterHoverRevealSuppressed(value)
    } catch (error) {
      console.warn("Timez: could not update bar hover state: " + error)
    }
  }

  function open() {
    refresh()
    controller.show()
    Qt.callLater(function() {
      if (root.opened) root.setCenterHoverRevealSuppressed(true)
    })
  }

  function close() {
    // Release keyboard/pointer ownership before any optional UI cleanup.
    controller.hide()
    root.setCenterHoverRevealSuppressed(false)
    if (editingZone) cancelAdd()
  }

  function toggle() { opened ? close() : open() }

  function switchPanel(direction) {
    if (bar && typeof bar.switchPanelFrom === "function")
      return bar.switchPanelFrom(barIdentity, direction)
    return false
  }

  onSettingsChanged: refresh()

  Timer {
    interval: 60000
    running: true
    repeat: true
    onTriggered: root.refresh()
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
          console.warn("Timez: could not parse panel snapshot: " + error)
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

  Timer {
    id: citySearchDebounce
    interval: 120
    onTriggered: root.requestCities()
  }

  Process {
    id: citySearchProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var response = JSON.parse(String(text || "{}"))
          root.citySuggestions = root.editingZone && response.query === root.cityActiveQuery
            ? (response.cities || []).slice(0, 10) : []
          root.citySuggestionIndex = 0
        } catch (error) {
          root.citySuggestions = []
          console.warn("Timez: could not parse city search: " + error)
        }
      }
    }
    onExited: function(exitCode) {
      if (root.cityPendingQuery !== root.cityActiveQuery) Qt.callLater(root.startCitySearch)
    }
  }

  KeyboardPanel {
    id: panel
    anchorItem: root.anchorItem
    owner: root.barIdentity
    bar: root.bar
    open: root.opened
    centerOnBar: true
    focusTarget: keyCatcher
    contentWidth: panel.fittedContentWidth(Style.space(500))
    contentHeight: panel.fittedContentHeight(contentColumn.implicitHeight, Style.space(620))

    PanelKeyCatcher {
      id: keyCatcher
      anchors.fill: parent
      blocked: root.editingZone
      onCloseRequested: root.close()
      onReturnRequested: root.beginAdd()
      onTabRequested: function(direction) { root.switchPanel(direction) }
      onTextKey: function(text) {
        if (text === "n" || text === "N") {
          root.travelHours = 0
          root.refresh()
        }
      }

      Flickable {
        anchors.fill: parent
        contentWidth: width
        contentHeight: contentColumn.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        interactive: contentHeight > height

        Column {
          id: contentColumn
          width: parent.width
          spacing: Style.space(14)

          Row {
            width: parent.width
            spacing: Style.space(10)

            Column {
              width: parent.width - nowButton.width - parent.spacing
              spacing: Style.space(3)

              Text {
                text: "WORLD CLOCKS"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.title
                font.bold: true
                font.letterSpacing: 1
              }
              Text {
                text: root.travelHours === 0 ? "At a glance" : "Time travel " + root.travelLabel()
                color: Qt.darker(root.foreground, 1.5)
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }
            }

            Rectangle {
              id: nowButton
              width: Style.space(58)
              height: Style.space(28)
              radius: Style.cornerRadius
              color: nowMouse.containsMouse ? Style.hoverFillFor(root.foreground, Color.accent) : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.07)

              Text {
                anchors.centerIn: parent
                text: "Now"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                font.bold: true
              }
              MouseArea {
                id: nowMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                  root.travelHours = 0
                  root.refresh()
                }
              }
            }
          }

          Column {
            width: parent.width
            spacing: Style.space(4)

            Row {
              width: parent.width
              spacing: Style.space(10)

              Text {
                width: Style.space(32)
                text: "−12"
                color: Qt.darker(root.foreground, 1.5)
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                anchors.verticalCenter: parent.verticalCenter
              }
              PanelSlider {
                id: travelSlider
                width: parent.width - Style.space(108)
                bar: root.bar
                minimum: -12
                maximum: 24
                step: 1
                integer: true
                tickCount: 7
                value: root.travelHours
                anchors.verticalCenter: parent.verticalCenter
                onMoved: function(value) {
                  root.travelHours = Math.round(value)
                  root.refresh()
                }
              }
              Text {
                width: Style.space(56)
                text: root.travelLabel()
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.body
                font.bold: true
                horizontalAlignment: Text.AlignRight
                anchors.verticalCenter: parent.verticalCenter
              }
            }

            Text {
              anchors.horizontalCenter: parent.horizontalCenter
              text: "Drag to compare the same moment across every zone"
              color: Qt.darker(root.foreground, 1.6)
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }
          }

          Rectangle {
            width: parent.width
            height: Style.spacing.hairline
            color: root.foreground
            opacity: 0.12
          }

          Column {
            width: parent.width
            spacing: Style.space(3)

            Repeater {
              model: root.snapshot

              Rectangle {
                required property var modelData
                required property int index
                width: parent.width
                height: Style.space(64)
                radius: Style.cornerRadius
                color: rowMouse.hovered ? Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.055) : "transparent"

                Row {
                  anchors.fill: parent
                  anchors.leftMargin: Style.space(10)
                  anchors.rightMargin: Style.space(8)
                  spacing: Style.space(10)

                  Text {
                    width: Style.space(34)
                    anchors.verticalCenter: parent.verticalCenter
                    text: modelData.emoji || "󰥔"
                    color: root.foreground
                    font.pixelSize: Style.font.heading
                    horizontalAlignment: Text.AlignHCenter
                  }

                  Column {
                    width: parent.width - Style.space(188)
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: Style.space(3)

                    Text {
                      width: parent.width
                      text: modelData.label
                      textFormat: Text.PlainText
                      elide: Text.ElideRight
                      color: root.foreground
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.body
                      font.bold: true
                    }
                    Text {
                      width: parent.width
                      text: modelData.valid ? modelData.weekday + " · " + modelData.date + " · " + root.utcOffset(modelData) : root.utcOffset(modelData)
                      textFormat: Text.PlainText
                      elide: Text.ElideRight
                      color: Qt.darker(root.foreground, 1.55)
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                    }
                  }

                  Text {
                    width: Style.space(82)
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.clockText(modelData)
                    color: modelData.valid ? root.foreground : Qt.darker(root.foreground, 1.7)
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.title
                    font.bold: true
                    horizontalAlignment: Text.AlignRight
                  }

                  Text {
                    width: Style.space(24)
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.dayMarker(modelData)
                    color: Color.accent
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.caption
                    font.bold: true
                    horizontalAlignment: Text.AlignHCenter
                  }

                  Text {
                    width: Style.space(20)
                    anchors.verticalCenter: parent.verticalCenter
                    text: "×"
                    color: removeMouse.containsMouse ? root.foreground : Qt.darker(root.foreground, 1.65)
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.heading
                    horizontalAlignment: Text.AlignHCenter

                    MouseArea {
                      id: removeMouse
                      anchors.fill: parent
                      anchors.margins: -Style.space(8)
                      hoverEnabled: true
                      cursorShape: Qt.PointingHandCursor
                      onClicked: root.removeZone(index)
                    }
                  }
                }

                HoverHandler { id: rowMouse }
              }
            }

            Text {
              visible: root.snapshot.length === 0
              width: parent.width
              horizontalAlignment: Text.AlignHCenter
              text: "No clocks yet"
              color: Qt.darker(root.foreground, 1.5)
              font.family: root.fontFamily
              font.pixelSize: Style.font.body
              topPadding: Style.space(12)
              bottomPadding: Style.space(12)
            }
          }

          Rectangle {
            visible: !root.editingZone
            width: parent.width
            height: Style.space(36)
            radius: Style.cornerRadius
            color: addMouse.containsMouse ? Style.hoverFillFor(root.foreground, Color.accent) : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.05)

            Text {
              anchors.centerIn: parent
              text: "+  Add zone"
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.body
              font.bold: true
            }
            MouseArea {
              id: addMouse
              anchors.fill: parent
              hoverEnabled: true
              cursorShape: Qt.PointingHandCursor
              onClicked: root.beginAdd()
            }
          }

          Column {
            visible: root.editingZone
            width: parent.width
            spacing: Style.space(8)

            Text {
              text: "ADD A TIME ZONE"
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              font.bold: true
              font.letterSpacing: 1
            }

            Row {
              width: parent.width
              spacing: Style.space(8)

              TextField {
                id: timezoneField
                width: parent.width * 0.45
                placeholderText: "Search city or country"
                foreground: root.foreground
                font.family: root.fontFamily
                onTextChanged: {
                  if (root.editingZone && !root.applyingCitySuggestion) citySearchDebounce.restart()
                }
                Keys.onPressed: function(event) {
                  if (event.key === Qt.Key_Escape) {
                    root.cancelAdd()
                    event.accepted = true
                  } else if (event.key === Qt.Key_Down && root.citySuggestions.length > 0) {
                    root.citySuggestionIndex = Math.min(root.citySuggestions.length - 1, root.citySuggestionIndex + 1)
                    event.accepted = true
                  } else if (event.key === Qt.Key_Up && root.citySuggestions.length > 0) {
                    root.citySuggestionIndex = Math.max(0, root.citySuggestionIndex - 1)
                    event.accepted = true
                  } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                    if (root.citySuggestions.length > 0) root.chooseCity(root.citySuggestions[root.citySuggestionIndex])
                    else root.addZone()
                    event.accepted = true
                  }
                }
              }
              TextField {
                id: labelField
                width: parent.width * 0.35
                placeholderText: "Label (optional)"
                foreground: root.foreground
                font.family: root.fontFamily
                Keys.onPressed: function(event) {
                  if (event.key === Qt.Key_Escape) { root.cancelAdd(); event.accepted = true }
                  else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) { root.addZone(); event.accepted = true }
                }
              }
              TextField {
                id: emojiField
                width: parent.width - timezoneField.width - labelField.width - parent.spacing * 2
                placeholderText: "Emoji"
                foreground: root.foreground
                Keys.onPressed: function(event) {
                  if (event.key === Qt.Key_Escape) { root.cancelAdd(); event.accepted = true }
                  else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) { root.addZone(); event.accepted = true }
                }
              }
            }

            Column {
              visible: root.citySuggestions.length > 0
              width: parent.width
              spacing: 0

              Repeater {
                model: root.citySuggestions

                Rectangle {
                  required property var modelData
                  required property int index
                  width: parent.width
                  height: Style.space(42)
                  radius: Style.cornerRadius
                  color: index === root.citySuggestionIndex
                    ? Style.hoverFillFor(root.foreground, Color.accent) : "transparent"

                  Row {
                    anchors.fill: parent
                    anchors.leftMargin: Style.space(10)
                    anchors.rightMargin: Style.space(10)
                    spacing: Style.space(10)

                    Column {
                      width: parent.width - zoneId.implicitWidth - parent.spacing
                      anchors.verticalCenter: parent.verticalCenter
                      spacing: Style.space(2)

                      Text {
                        width: parent.width
                        text: modelData.city
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        color: index === root.citySuggestionIndex
                          ? Style.hoverStateColor(root.foreground, Color.accent) : root.foreground
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.body
                        font.bold: true
                      }
                      Text {
                        width: parent.width
                        text: modelData.description
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        color: Qt.darker(root.foreground, 1.55)
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.caption
                      }
                    }

                    Text {
                      id: zoneId
                      anchors.verticalCenter: parent.verticalCenter
                      text: modelData.timezone
                      textFormat: Text.PlainText
                      color: Qt.darker(root.foreground, 1.45)
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                    }
                  }

                  MouseArea {
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onPositionChanged: root.citySuggestionIndex = index
                    onClicked: root.chooseCity(modelData)
                  }
                }
              }
            }

            Row {
              anchors.right: parent.right
              spacing: Style.space(8)

              Rectangle {
                width: Style.space(66)
                height: Style.space(30)
                radius: Style.cornerRadius
                color: cancelMouse.containsMouse ? Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.09) : "transparent"
                Text { anchors.centerIn: parent; text: "Cancel"; color: root.foreground; font.family: root.fontFamily; font.pixelSize: Style.font.caption }
                MouseArea { id: cancelMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.cancelAdd() }
              }
              Rectangle {
                width: Style.space(66)
                height: Style.space(30)
                radius: Style.cornerRadius
                color: saveMouse.containsMouse ? Style.hoverStateColor(root.foreground, Color.accent) : root.foreground
                Text { anchors.centerIn: parent; text: "Add"; color: root.bar ? root.bar.background : Color.background; font.family: root.fontFamily; font.pixelSize: Style.font.caption; font.bold: true }
                MouseArea { id: saveMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.addZone() }
              }
            }

            Text {
              text: "Searches 34,000+ cities and the full IANA city list — no network needed."
              color: Qt.darker(root.foreground, 1.6)
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }
          }
        }
      }
    }
  }
}
