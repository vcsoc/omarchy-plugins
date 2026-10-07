import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui
import "assets/MapData.js" as MapData

Item {
  id: root

  property var shell: null
  property var manifest: null
  property bool opened: false
  property var stations: []
  property var globeStations: []
  property var countryFeatures: MapData.countries
  property var countries: []
  property var favorites: []
  property var selectedStation: null
  property var playerState: ({ running: false, paused: false, muted: false, volume: 70, title: "", station: null })
  property string mode: "popular"
  property string heading: "Popular worldwide"
  property string message: ""
  property bool loading: false
  property bool pendingRandom: false
  property bool geometryInitialized: false
  property bool geometryReady: false
  property bool restoringGeometry: false
  readonly property var continentRegions: [
    { name: "Africa", latitude: 4, longitude: 20 },
    { name: "Europe", latitude: 50, longitude: 15 },
    { name: "Asia", latitude: 34, longitude: 92 },
    { name: "North America", latitude: 38, longitude: -102 },
    { name: "South America", latitude: -17, longitude: -60 },
    { name: "Oceania", latitude: -25, longitude: 135 },
    { name: "Antarctica", latitude: -73, longitude: 0 }
  ]
  readonly property string helper: String(Qt.resolvedUrl("global_radio.py")).replace("file://", "")
  readonly property color background: Color.menu.background
  readonly property color foreground: Color.menu.text
  readonly property color scrim: Color.menu.scrim
  readonly property color accent: Color.accent
  readonly property string fontFamily: Style.font.menuFamily

  function open(payloadJson) {
    var payload = ({})
    try { payload = JSON.parse(payloadJson || "{}") } catch (error) { payload = ({}) }
    geometryReady = false
    opened = true
    message = ""
    Qt.callLater(function() { keyCatcher.forceActiveFocus() })
    if (stations.length === 0) fetchStations("popular", "")
    if (globeStations.length === 0) loadWorldStations()
    if (countries.length === 0) loadCountries()
    loadFavorites()
    loadWindowPosition()
    refreshStatus()
    if (payload.action === "random") {
      pendingRandom = true
      if (stations.length > 0) playRandom()
    }
  }

  function close() { opened = false }
  function dismiss() {
    saveWindowPosition()
    opened = false
    if (shell && typeof shell.hide === "function") shell.hide((manifest && manifest.id) || "global-radio")
  }
  function toggle() { opened ? dismiss() : open("{}") }

  function fetchStations(nextMode, query) {
    if (fetchProcess.running) return
    loading = true
    message = ""
    mode = nextMode
    if (nextMode === "search") heading = "Search: " + query
    else if (nextMode === "country") heading = "Stations in " + query.toUpperCase()
    else heading = "Popular worldwide"
    fetchProcess.command = ["python3", helper, "fetch", nextMode, query, "--limit", "180"]
    fetchProcess.running = true
  }

  function loadWorldStations() {
    if (!worldProcess.running) {
      worldProcess.command = ["python3", helper, "fetch", "world", "", "--limit", "1000"]
      worldProcess.running = true
    }
  }

  function globeCatalog() {
    var output = []
    var seen = ({})
    var groups = [stations, globeStations]
    for (var groupIndex = 0; groupIndex < groups.length; groupIndex++) {
      var rows = Array.isArray(groups[groupIndex]) ? groups[groupIndex] : []
      for (var rowIndex = 0; rowIndex < rows.length; rowIndex++) {
        var row = rows[rowIndex]
        if (!row || row.latitude === null || row.longitude === null || seen[row.uuid]) continue
        seen[row.uuid] = true
        output.push(row)
      }
    }
    return output
  }

  function loadCountries() {
    if (!countriesProcess.running) {
      countriesProcess.command = ["python3", helper, "countries"]
      countriesProcess.running = true
    }
  }

  function loadWindowPosition() {
    geometrySaveTimer.stop()
    restoringGeometry = true
    geometryReady = false
    restoreGeometryTimer.restart()
  }

  function saveWindowPosition() {
    if (!geometryReady || restoringGeometry) return
    if (positionProcess.running) { geometrySaveTimer.restart(); return }
    positionProcess.command = ["python3", helper, "window-geometry", "capture"]
    positionProcess.running = true
  }

  function loadFavorites() {
    if (!favoritesProcess.running) {
      favoritesProcess.command = ["python3", helper, "favorites"]
      favoritesProcess.running = true
    }
  }

  function showFavorites() {
    mode = "favorites"
    heading = "Favorites"
    stations = favorites.slice()
  }

  function showHistory() {
    if (historyProcess.running) return
    mode = "history"
    heading = "Recently played"
    historyProcess.command = ["python3", helper, "history"]
    historyProcess.running = true
  }

  function playStation(station) {
    if (!station || playerProcess.running) return
    selectedStation = station
    message = "Connecting to " + station.name + "…"
    playerProcess.command = ["python3", helper, "play", JSON.stringify(station)]
    playerProcess.running = true
  }

  function playRandom() {
    pendingRandom = false
    if (!stations.length) { fetchStations("popular", ""); pendingRandom = true; return }
    playStation(stations[Math.floor(Math.random() * stations.length)])
  }

  function activeStation() {
    if (playerState.running && playerState.station) return playerState.station
    return selectedStation
  }

  function playAdjacent(offset) {
    if (!stations.length) return
    var current = -1
    var playing = activeStation()
    if (playing) {
      for (var index = 0; index < stations.length; index++) {
        if (stations[index].uuid === playing.uuid) { current = index; break }
      }
    }
    var next = (current + offset + stations.length) % stations.length
    playStation(stations[next])
  }

  function playerAction(action, value) {
    if (controlProcess.running) return
    var command = ["python3", helper, "control", action]
    if (value !== undefined) command.push(String(value))
    controlProcess.command = command
    controlProcess.running = true
  }

  function refreshStatus() {
    if (!statusProcess.running) {
      statusProcess.command = ["python3", helper, "status"]
      statusProcess.running = true
    }
  }

  function isFavorite(station) {
    if (!station) return false
    for (var i = 0; i < favorites.length; i++) if (favorites[i].uuid === station.uuid) return true
    return false
  }

  function toggleFavorite(station) {
    if (!station || favoriteToggleProcess.running) return
    favoriteToggleProcess.command = ["python3", helper, "favorites", JSON.stringify(station)]
    favoriteToggleProcess.running = true
  }

  function applyJson(text, fallback) {
    try {
      var value = JSON.parse(String(text || ""))
      if (value && value.error) { message = value.error; return fallback }
      return value
    } catch (error) {
      message = "Could not read helper response"
      return fallback
    }
  }

  Timer { interval: 3000; repeat: true; running: root.opened; onTriggered: root.refreshStatus() }
  Timer {
    interval: 500
    repeat: true
    running: root.opened && root.geometryReady && !root.restoringGeometry
    onTriggered: root.saveWindowPosition()
  }

  Process {
    id: worldProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var value = root.applyJson(text, [])
        root.globeStations = Array.isArray(value) ? value : []
      }
    }
  }

  Process {
    id: fetchProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var value = root.applyJson(text, [])
        root.stations = Array.isArray(value) ? value : []
        if (root.stations.length && !(root.playerState.running && root.playerState.station)) root.selectedStation = root.stations[0]
      }
    }
    onExited: function(code) { root.loading = false; if (root.pendingRandom) root.playRandom() }
  }
  Process {
    id: countriesProcess
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: { var v = root.applyJson(text, []); root.countries = Array.isArray(v) ? v : [] } }
  }
  Process {
    id: favoritesProcess
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: { var v = root.applyJson(text, []); root.favorites = Array.isArray(v) ? v : [] } }
  }
  Process {
    id: historyProcess
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: { var v = root.applyJson(text, []); root.stations = Array.isArray(v) ? v : [] } }
  }
  Process {
    id: playerProcess
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: { var v = root.applyJson(text, null); if (v) root.message = "Playing " + v.name } }
    onExited: function(code) { root.refreshStatus(); root.loadFavorites() }
  }
  Process {
    id: statusProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var value = root.applyJson(text, null)
        if (value) {
          root.playerState = value
          if (value.running && value.station) root.selectedStation = value.station
        }
      }
    }
  }
  Process {
    id: controlProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var value = root.applyJson(text, null)
        if (value) {
          root.playerState = value
          if (value.running && value.station) root.selectedStation = value.station
        }
      }
    }
  }
  Process {
    id: positionProcess
    stdout: StdioCollector { waitForEnd: true }
    onExited: function(code) {
      if (root.restoringGeometry) {
        root.restoringGeometry = false
        root.geometryInitialized = true
        root.geometryReady = true
      }
    }
  }
  Process {
    id: favoriteToggleProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var value = root.applyJson(text, [])
        root.favorites = Array.isArray(value) ? value : []
        if (root.mode === "favorites") root.stations = root.favorites.slice()
      }
    }
  }

  Timer {
    id: geometrySaveTimer
    interval: 700
    onTriggered: if (root.opened) root.saveWindowPosition()
  }
  Timer {
    id: restoreGeometryTimer
    interval: 350
    onTriggered: {
      if (positionProcess.running) { restart(); return }
      positionProcess.command = ["python3", root.helper, "window-geometry", "restore"]
      positionProcess.running = true
    }
  }

  FloatingWindow {
    id: window
    visible: root.opened
    title: "Global Radio"
    color: "transparent"
    implicitWidth: Style.space(1260)
    implicitHeight: Style.space(850)
    minimumSize: Qt.size(Style.space(900), Style.space(650))
    maximumSize: Qt.size(Style.space(1800), Style.space(1400))
    onWidthChanged: if (root.geometryReady && !root.restoringGeometry) geometrySaveTimer.restart()
    onHeightChanged: if (root.geometryReady && !root.restoringGeometry) geometrySaveTimer.restart()

    BorderSurface {
      id: card
      anchors.fill: parent
      visible: root.geometryReady
      radius: Style.cornerRadius
      color: root.background
      borderSpec: Border.surfaceSpec("menu", "border", Color.menu.border, Math.max(1, Style.space(2)))
      padding: Style.spacing.panelPadding

      MouseArea { anchors.fill: parent; onClicked: {} }

      Item {
        id: keyCatcher
        anchors.fill: parent
        focus: true
        Keys.priority: Keys.BeforeItem
        Keys.onPressed: function(event) {
          if (event.key === Qt.Key_Escape) {
            if (searchField.text.length > 0) searchField.clear()
            else root.dismiss()
            event.accepted = true
          }
          else if (event.key === Qt.Key_Space) { root.playerAction("toggle"); event.accepted = true }
          else if (event.key === Qt.Key_R) { root.playRandom(); event.accepted = true }
          else if (event.key === Qt.Key_F && root.selectedStation) { root.toggleFavorite(root.selectedStation); event.accepted = true }
        }
      }

      Column {
        anchors.fill: parent
        anchors.topMargin: card.contentTopInset
        anchors.rightMargin: card.contentRightInset
        anchors.bottomMargin: card.contentBottomInset
        anchors.leftMargin: card.contentLeftInset
        spacing: Style.space(10)

        Row {
          width: parent.width
          spacing: Style.space(7)

          Text {
            id: titleText
            width: Style.space(142)
            anchors.verticalCenter: parent.verticalCenter
            text: "GLOBAL RADIO"
            color: root.foreground
            font.family: root.fontFamily
            font.pixelSize: Style.font.title
            font.bold: true
            font.letterSpacing: 1

            MouseArea {
              anchors.fill: parent
              hoverEnabled: true
              cursorShape: Qt.SizeAllCursor
              onPressed: window.startSystemMove()
              onReleased: geometrySaveTimer.restart()
            }
          }
          Item {
            id: searchBox
            width: parent.width - Style.space(142) - popularButton.width - favoritesButton.width - historyButton.width - closeButton.width - parent.spacing * 5
            height: searchField.implicitHeight

            TextField {
              id: searchField
              anchors.fill: parent
              anchors.rightMargin: clearSearch.visible ? clearSearch.width : 0
              placeholderText: "Search stations…"
              foreground: root.foreground
              font.family: root.fontFamily
              onAccepted: if (text.trim()) root.fetchStations("search", text.trim())
            }
            Button {
              id: clearSearch
              anchors.right: parent.right
              anchors.verticalCenter: parent.verticalCenter
              text: "X"
              foreground: root.foreground
              visible: searchField.text.length > 0
              onClicked: { searchField.clear(); searchField.forceActiveFocus() }
            }
          }
          Button { id: popularButton; text: "Popular"; foreground: root.foreground; onClicked: root.fetchStations("popular", "") }
          Button { id: favoritesButton; text: "Favorites"; foreground: root.foreground; onClicked: root.showFavorites() }
          Button { id: historyButton; text: "History"; foreground: root.foreground; onClicked: root.showHistory() }
          Button { id: closeButton; text: "Close"; foreground: root.foreground; onClicked: root.dismiss() }
        }

        Row {
          width: parent.width
          height: parent.height - Style.space(104)
          spacing: Style.space(12)

          Column {
            width: parent.width - stationColumn.width - parent.spacing
            height: parent.height

            Rectangle {
              id: globeFrame
              width: parent.width
              height: parent.height
              radius: Style.cornerRadius
              color: "#05070a"
              border.width: Math.max(1, Style.space(1))
              border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.16)
              clip: true

              Globe {
                id: globe
                anchors.fill: parent
                anchors.margins: Style.space(4)
                stations: root.globeCatalog()
                countries: root.countryFeatures
                foreground: root.foreground
                accent: root.accent
                onStationClicked: function(station) { root.selectedStation = station; root.playStation(station) }
              }

              Text {
                anchors.left: parent.left
                anchors.bottom: parent.bottom
                anchors.margins: Style.space(8)
                text: root.globeCatalog().length + " signals  ·  drag to rotate  ·  wheel to zoom"
                color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.58)
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }
            }
          }

          Column {
            id: stationColumn
            width: Style.space(510)
            height: parent.height
            spacing: Style.space(5)

            Item {
              id: continentRow
              width: parent.width
              height: Style.space(28)

              Repeater {
                model: root.continentRegions
                Rectangle {
                  required property int index
                  required property var modelData
                  x: Math.round(index * continentRow.width / root.continentRegions.length)
                  width: Math.ceil(continentRow.width / root.continentRegions.length)
                  height: continentRow.height
                  radius: Style.cornerRadius
                  color: continentMouse.containsMouse
                    ? Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.09)
                    : "transparent"

                  Text {
                    anchors.centerIn: parent
                    text: modelData.name
                    color: root.foreground
                    font.family: root.fontFamily
                    font.pixelSize: Math.max(8, Style.font.caption - 1)
                  }
                  MouseArea {
                    id: continentMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: globe.focusRegion(modelData.latitude, modelData.longitude)
                  }
                }
              }
            }

            BorderSurface {
              width: parent.width
              height: parent.height - continentRow.height - parent.spacing
              radius: Style.cornerRadius
            color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.035)
            borderSpec: Border.controlSpec("normal", root.foreground, root.accent)
            padding: Style.space(8)

            ListView {
              id: stationList
              anchors.fill: parent
              anchors.topMargin: parent.contentTopInset
              anchors.rightMargin: parent.contentRightInset
              anchors.bottomMargin: parent.contentBottomInset
              anchors.leftMargin: parent.contentLeftInset
              model: root.stations
              clip: true
              spacing: Style.space(3)

              delegate: Rectangle {
                required property var modelData
                width: stationList.width
                height: Style.space(50)
                radius: Style.cornerRadius
                color: root.selectedStation && root.selectedStation.uuid === modelData.uuid
                  ? Style.selectedFillFor(root.foreground, root.accent) : "transparent"

                Column {
                  anchors.left: parent.left
                  anchors.right: rowFavorite.left
                  anchors.verticalCenter: parent.verticalCenter
                  anchors.leftMargin: Style.space(8)
                  anchors.rightMargin: Style.space(5)
                  spacing: Style.space(2)
                  Text { width: parent.width; text: modelData.name; textFormat: Text.PlainText; elide: Text.ElideRight; color: root.foreground; font.family: root.fontFamily; font.pixelSize: Style.font.body; font.bold: true }
                  Text { width: parent.width; text: [modelData.countryCode, modelData.codec, modelData.bitrate ? modelData.bitrate + " kbps" : ""].filter(function(v) { return v }).join(" · "); elide: Text.ElideRight; color: Qt.darker(root.foreground, 1.5); font.family: root.fontFamily; font.pixelSize: Style.font.caption }
                }

                Rectangle {
                  id: rowFavorite
                  width: Style.space(34)
                  height: parent.height
                  anchors.right: parent.right
                  color: favoriteMouse.containsMouse
                    ? Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.09)
                    : "transparent"

                  Text {
                    anchors.centerIn: parent
                    text: root.isFavorite(modelData) ? "★" : "☆"
                    color: root.foreground
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.body
                  }
                  MouseArea {
                    id: favoriteMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.toggleFavorite(modelData)
                  }
                }

                MouseArea {
                  anchors.left: parent.left
                  anchors.top: parent.top
                  anchors.right: rowFavorite.left
                  anchors.bottom: parent.bottom
                  hoverEnabled: true
                  cursorShape: Qt.PointingHandCursor
                  onClicked: { root.selectedStation = modelData; root.playStation(modelData) }
                }
              }
            }
            }
          }
        }

        PanelSeparator { foreground: root.foreground }

        Row {
          width: parent.width
          spacing: Style.space(8)

          Column {
            width: parent.width - controls.width - parent.spacing
            spacing: Style.space(2)
            Text { width: parent.width; text: root.playerState.running ? (root.playerState.title || (root.playerState.station ? root.playerState.station.name : "Playing")) : "Nothing playing"; textFormat: Text.PlainText; elide: Text.ElideRight; color: root.foreground; font.family: root.fontFamily; font.pixelSize: Style.font.body; font.bold: true }
            Text { width: parent.width; text: root.message || (root.activeStation() ? [root.activeStation().country, root.activeStation().state, root.activeStation().tags].filter(function(value) { return value }).join(" · ") : "Select a station on the globe or in the list"); textFormat: Text.PlainText; elide: Text.ElideRight; color: Qt.darker(root.foreground, 1.5); font.family: root.fontFamily; font.pixelSize: Style.font.caption }
          }

          Row {
            id: controls
            anchors.verticalCenter: parent.verticalCenter
            spacing: Style.space(5)

            Button {
              text: root.isFavorite(root.activeStation()) ? "★" : "☆"
              tooltipText: root.isFavorite(root.activeStation()) ? "Remove station from favorites" : "Add station to favorites"
              foreground: root.foreground
              enabled: root.activeStation() !== null
              onClicked: root.toggleFavorite(root.activeStation())
            }
            Button {
              text: "󰒮"
              tooltipText: "Play previous station"
              foreground: root.foreground
              enabled: root.stations.length > 0
              onClicked: root.playAdjacent(-1)
            }
            Button {
              text: root.playerState.paused ? "󰐊" : "󰏤"
              tooltipText: root.playerState.paused ? "Resume playback" : "Pause playback"
              foreground: root.foreground
              enabled: root.playerState.running
              onClicked: root.playerAction("toggle")
            }
            Button {
              text: "󰒭"
              tooltipText: "Play next station"
              foreground: root.foreground
              enabled: root.stations.length > 0
              onClicked: root.playAdjacent(1)
            }
            Button {
              text: "󰓛"
              tooltipText: "Stop playback"
              foreground: root.foreground
              enabled: root.playerState.running
              onClicked: root.playerAction("stop")
            }
            Button {
              text: root.playerState.muted ? "󰖁" : "󰕾"
              tooltipText: root.playerState.muted ? "Unmute radio" : "Mute radio"
              foreground: root.foreground
              active: Boolean(root.playerState.muted)
              onClicked: root.playerAction("mute")
            }
            PanelSlider {
              id: volumeSlider
              width: Style.space(112)
              anchors.verticalCenter: parent.verticalCenter
              minimum: 0
              maximum: 100
              step: 5
              integer: true
              value: Number(root.playerState.volume || 0)
              trackColor: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.20)
              fillColor: root.accent
              knobColor: root.foreground
              Controls.ToolTip.visible: volumeHover.hovered
              Controls.ToolTip.text: "Set radio volume to " + Math.round(liveValue) + "%"
              Controls.ToolTip.delay: 400
              HoverHandler { id: volumeHover }
              onReleased: function(value) { root.playerAction("volume", Math.round(value)) }
            }
            Text {
              width: Style.space(34)
              anchors.verticalCenter: parent.verticalCenter
              horizontalAlignment: Text.AlignRight
              text: Math.round(volumeSlider.liveValue) + "%"
              color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.72)
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }
          }
        }
      }
    }
  }
}
