import QtQuick
import QtQuick.Controls as Controls
import Quickshell.Io
import qs.Commons
import qs.Ui

Panel {
  id: root
  moduleName: "paneweave"
  ipcTarget: "paneweave"
  manageIpc: false

  property var anchorItem: null
  property var hostWidget: null
  readonly property var barIdentity: hostWidget || root
  readonly property string helper: String(Qt.resolvedUrl("paneweave.py")).replace("file://", "")
  readonly property color foreground: bar ? bar.foreground : Color.foreground
  readonly property bool editorMode: displayStatus.mode === "free" || displayStatus.layout === "custom"
  property var status: ({ connected: false, monitors: [], gap: 8, edgeMargin: 8 })
  property var displayStatus: ({ connected: false, windows: 0, floating: 0, tiled: 0, mode: "unavailable", modeLabel: "Checking…", layout: "" })
  property string selectedMonitor: ""
  property bool settingsOpen: false
  readonly property bool allWorkspaces: status.changeScope === "all"
  property var zoneDrafts: ({})
  property int gridRows: 2
  property int gridColumns: 2
  property int gapSize: 8
  property int edgeMargin: 8
  property var freeZones: [({ x: 0.03, y: 0.05, w: 0.45, h: 0.90 }), ({ x: 0.52, y: 0.05, w: 0.45, h: 0.90 })]
  property int selectedZone: 0
  property bool editorLoaded: false
  property string message: "Ready"
  property string actionOutput: ""
  property string actionError: ""
  property var pendingCommand: []
  property double suppressRefreshUntil: 0

  function clamp(value, minimum, maximum) { return Math.max(minimum, Math.min(maximum, value)) }

  function draftKey(name, workspaceId) {
    return allWorkspaces ? "all" : name + ":" + workspaceId
  }

  function chooseMonitor(name) {
    if (editorLoaded && selectedMonitor) {
      var savedDrafts = ({})
      for (var key in zoneDrafts) savedDrafts[key] = zoneDrafts[key]
      savedDrafts[draftKey(selectedMonitor, displayStatus.workspaceId)] = ({ zones: freeZones, rows: gridRows, columns: gridColumns })
      zoneDrafts = savedDrafts
    }
    selectedMonitor = name
    var monitors = status.monitors || []
    for (var index = 0; index < monitors.length; index++) {
      if (monitors[index].name !== name) continue
      displayStatus = monitors[index]
      var draft = zoneDrafts[draftKey(name, monitors[index].workspaceId)]
      freeZones = draft ? draft.zones : (monitors[index].editorZones || freeZones)
      gridRows = draft ? draft.rows : Number(monitors[index].rows || 2)
      gridColumns = draft ? draft.columns : Number(monitors[index].columns || 2)
      gapSize = Number(monitors[index].gap === undefined ? 8 : monitors[index].gap)
      edgeMargin = Number(monitors[index].edgeMargin === undefined ? 8 : monitors[index].edgeMargin)
      selectedZone = Math.min(selectedZone, freeZones.length - 1)
      editorLoaded = true
      return
    }
  }

  function refreshSelectedDisplay() {
    var monitors = status.monitors || []
    if (!monitors.length) return
    var name = selectedMonitor
    if (!name) {
      for (var index = 0; index < monitors.length; index++)
        if (monitors[index].focused) name = monitors[index].name
      if (!name) name = monitors[0].name
      chooseMonitor(name)
      return
    }
    for (var position = 0; position < monitors.length; position++) {
      if (monitors[position].name !== name) continue
      if (!editorLoaded || displayStatus.workspaceId !== monitors[position].workspaceId) chooseMonitor(name)
      else displayStatus = monitors[position]
    }
  }

  function updateZone(index, x, y, width, height) {
    if (index < 0 || index >= freeZones.length) return
    var zones = freeZones.slice()
    var zone = ({})
    zone.x = clamp(x, 0, 0.95)
    zone.y = clamp(y, 0, 0.95)
    zone.w = clamp(width, 0.05, 1 - zone.x)
    zone.h = clamp(height, 0.05, 1 - zone.y)
    zones[index] = zone
    freeZones = zones
  }

  function addZone() {
    if (freeZones.length >= 12) { message = "Maximum 12 zones"; return }
    var offset = (freeZones.length % 5) * 0.035
    var zones = freeZones.slice()
    zones.push(({ x: 0.12 + offset, y: 0.12 + offset, w: 0.42, h: 0.42 }))
    freeZones = zones
    selectedZone = zones.length - 1
  }

  function removeZone() {
    if (freeZones.length <= 1) { message = "At least one zone is required"; return }
    var zones = freeZones.slice()
    zones.splice(selectedZone, 1)
    freeZones = zones
    selectedZone = Math.max(0, Math.min(selectedZone, zones.length - 1))
  }

  function resetZones() {
    freeZones = [({ x: 0.03, y: 0.05, w: 0.45, h: 0.90 }), ({ x: 0.52, y: 0.05, w: 0.45, h: 0.90 })]
    selectedZone = 0
  }

  function run(commandParts) {
    var next = ["python3", helper]
    for (var index = 0; index < commandParts.length; index++) next.push(commandParts[index])
    if (["layout", "grid", "custom", "spacing", "tile", "scrolling", "scroll-focus", "float-all"].indexOf(commandParts[0]) !== -1 && (!allWorkspaces || commandParts[0] === "scroll-focus") && displayStatus.workspaceId !== undefined) {
      next.push("--workspace")
      next.push(String(displayStatus.workspaceId))
    }
    // Mode labels come from compositor status, never an optimistic guess.
    if (actionProcess.running) {
      pendingCommand = next
      message = "Queued…"
      return
    }
    actionOutput = ""
    actionError = ""
    suppressRefreshUntil = Date.now() + 500
    message = "Working…"
    actionProcess.command = next
    actionProcess.running = true
  }

  function refresh() {
    if (Date.now() < suppressRefreshUntil) return
    if (!statusProcess.running) {
      statusProcess.command = ["python3", helper, "status"]
      statusProcess.running = true
    }
    if (hostWidget && typeof hostWidget.refresh === "function") hostWidget.refresh()
  }

  function open() { refresh(); controller.show() }
  function close() { controller.hide() }
  function toggle() { opened ? close() : open() }
  function switchPanel(direction) {
    return bar && typeof bar.switchPanelFrom === "function"
      ? bar.switchPanelFrom(barIdentity, direction) : false
  }

  Process {
    id: statusProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var next = JSON.parse(String(text || "{}"))
          if (root.status.changeScope !== next.changeScope) {
            root.zoneDrafts = ({})
            root.editorLoaded = false
          }
          root.status = next
          root.refreshSelectedDisplay()
          root.gapSize = Number(root.displayStatus.gap === undefined ? root.gapSize : root.displayStatus.gap)
          root.edgeMargin = Number(root.displayStatus.edgeMargin === undefined ? root.edgeMargin : root.displayStatus.edgeMargin)
        } catch (error) {
          root.status = ({ connected: false, monitors: [] })
          root.displayStatus = ({ connected: false, windows: 0, floating: 0, tiled: 0, mode: "unavailable", modeLabel: "Status unavailable", layout: "" })
        }
      }
    }
  }

  Process {
    id: actionProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.actionOutput = String(text || "")
    }
    stderr: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.actionError = String(text || "")
    }
    onExited: function(exitCode) {
      var result = ({})
      try { result = JSON.parse(root.actionOutput || "{}") } catch (error) {}
      if (exitCode === 0) root.message = result.modeLabel || "Applied successfully"
      else root.message = result.error || root.actionError.trim() || ("Action failed (exit " + exitCode + ")")
      root.suppressRefreshUntil = Date.now() + 250
      refreshAfterAction.restart()
      if (root.pendingCommand.length) {
        command = root.pendingCommand
        root.pendingCommand = []
        root.actionOutput = ""
        root.actionError = ""
        running = true
      }
    }
  }

  Timer {
    id: refreshAfterAction
    interval: 275
    onTriggered: root.refresh()
  }

  Timer {
    interval: 2000
    running: root.opened
    repeat: true
    onTriggered: root.refresh()
  }

  component ActionButton: Rectangle {
    required property string label
    required property var action
    property bool emphasized: false
    property real buttonWidth: 150
    width: buttonWidth
    height: 38
    radius: 8
    color: emphasized ? Color.accent : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, buttonMouse.containsMouse ? 0.17 : 0.09)
    border.width: 1
    border.color: emphasized ? Color.accent : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.18)
    Text {
      anchors.centerIn: parent
      text: parent.label
      color: parent.emphasized ? Color.background : root.foreground
      font.family: root.bar ? root.bar.fontFamily : Style.font.family
      font.pixelSize: 12
      font.bold: parent.emphasized
    }
    MouseArea { id: buttonMouse; anchors.fill: parent; hoverEnabled: true; onClicked: parent.action() }
  }

  component SectionTitle: Text {
    required property string label
    text: label
    color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.68)
    font.family: root.bar ? root.bar.fontFamily : Style.font.family
    font.pixelSize: 10
    font.bold: true
  }

  KeyboardPanel {
    id: panel
    anchorItem: root.anchorItem
    owner: root.barIdentity
    bar: root.bar
    open: root.opened
    centerOnBar: true
    focusTarget: keyCatcher
    contentWidth: panel.fittedContentWidth(Style.space(1000))
    contentHeight: panel.fittedContentHeight(landscapeContent.implicitHeight, Style.space(900))

    PanelKeyCatcher {
      id: keyCatcher
      anchors.fill: parent
      onCloseRequested: root.close()
      onTabRequested: function(direction) { root.switchPanel(direction) }

      Flickable {
        anchors.fill: parent
        contentWidth: width
        contentHeight: landscapeContent.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Controls.ScrollBar.vertical: Controls.ScrollBar { policy: Controls.ScrollBar.AsNeeded }

      Column {
        id: landscapeContent
        width: parent.width
        spacing: 12

        Row {
          width: parent.width
          Text {
            id: heading
            text: "Paneweave"
            color: root.foreground
            font.family: root.bar ? root.bar.fontFamily : Style.font.family
            font.pixelSize: 22
            font.bold: true
          }
          Item { width: Math.max(10, parent.width - heading.implicitWidth - actionMessage.width); height: 1 }
          Text {
            id: actionMessage
            width: 320
            text: root.message
            elide: Text.ElideRight
            horizontalAlignment: Text.AlignRight
            color: root.message.toLowerCase().indexOf("failed") === -1 && root.message.toLowerCase().indexOf("error") === -1 ? Color.accent : "#ff6b6b"
            font.pixelSize: 12
          }
        }

        Row {
          spacing: 10
          ActionButton { label: "Layout editor"; buttonWidth: 150; emphasized: !root.settingsOpen; action: function() { root.settingsOpen = false } }
          ActionButton { label: "Settings"; buttonWidth: 120; emphasized: root.settingsOpen; action: function() { root.settingsOpen = true } }
          Text {
            anchors.verticalCenter: parent.verticalCenter
            text: root.allWorkspaces ? "Scope: ALL WORKSPACES" : "Scope: workspace " + (root.displayStatus.workspaceId || "—")
            color: root.allWorkspaces ? "#ffcb79" : Color.accent
            font.pixelSize: 12
            font.bold: true
          }
        }

        Column {
          visible: root.settingsOpen
          width: parent.width
          spacing: 18
          SectionTitle { label: "WHERE SHOULD CHANGES APPLY?" }
          ActionButton {
            label: "This workspace only"
            buttonWidth: 250
            emphasized: !root.allWorkspaces
            action: function() { root.run(["scope", "workspace"]) }
          }
          Text {
            width: parent.width
            wrapMode: Text.WordWrap
            text: "Keep layouts, zones and spacing independent for each workspace. Changes affect only the active workspace on the display selected in the editor."
            color: root.foreground
            font.pixelSize: 13
          }
          ActionButton {
            label: "All workspaces"
            buttonWidth: 250
            emphasized: root.allWorkspaces
            action: function() { root.run(["scope", "all"]) }
          }
          Text {
            width: parent.width
            wrapMode: Text.WordWrap
            text: "Apply layout and Dwindle / Scrolling / Free mode commands to all existing regular workspaces, including hidden workspaces on every connected display. Each display uses its own work area. Scratchpad / special workspaces are excluded."
            color: root.foreground
            font.pixelSize: 13
          }
          Text {
            width: parent.width
            wrapMode: Text.WordWrap
            text: "Changing this setting does not move any windows. Per-workspace preferences are retained when switching scope. New workspaces inherit spacing and zone defaults; arranging new windows still requires Apply. Rotate, snapshots and single-window actions stay local."
            color: Color.accent
            font.pixelSize: 12
          }
        }

        Row {
          visible: !root.settingsOpen
          width: parent.width
          spacing: 18

          Column {
            width: Math.floor((parent.width - 18) * 0.57)
            spacing: 8

            SectionTitle { label: "DISPLAY" }
            Flow {
              width: parent.width
              spacing: 7
              Repeater {
                model: root.status.monitors || []
                ActionButton {
                  required property var modelData
                  label: (modelData.displayName || modelData.name) + "  ·  WS " + modelData.workspaceId
                  buttonWidth: 210
                  emphasized: root.selectedMonitor === modelData.name
                  action: function() { root.chooseMonitor(modelData.name) }
                }
              }
            }

            SectionTitle { label: root.editorMode ? "FREE PLACEMENT EDITOR" : "DESIGN A ZONED LAYOUT" }
            Text {
              text: root.editorMode
                ? root.freeZones.length + " editable zones  ·  drag to move  ·  resize from the corner"
                : root.gridColumns + " columns × " + root.gridRows + " rows  ·  " + (root.gridColumns * root.gridRows) + " zones"
              color: root.foreground
              font.pixelSize: 13
              font.bold: true
            }

            Item {
              width: parent.width
              height: 236

              Rectangle {
                id: previewFrame
                anchors.left: parent.left
                anchors.top: parent.top
                width: parent.width - 44
                height: 190
                radius: 10
                color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.045)
                border.width: 1
                border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.22)

                Canvas {
                  id: layoutCanvas
                  visible: !root.editorMode
                  anchors.fill: parent
                  anchors.margins: 8
                  onWidthChanged: requestPaint()
                  onHeightChanged: requestPaint()
                  onPaint: {
                    var context = getContext("2d")
                    context.clearRect(0, 0, width, height)
                    var edge = 3 + root.edgeMargin * 0.32
                    var gap = 2 + root.gapSize * 0.32
                    var usableWidth = width - edge * 2
                    var usableHeight = height - edge * 2
                    var cellWidth = (usableWidth - gap * (root.gridColumns - 1)) / root.gridColumns
                    var cellHeight = (usableHeight - gap * (root.gridRows - 1)) / root.gridRows
                    context.lineWidth = 1.5
                    context.strokeStyle = String(Color.accent)
                    context.fillStyle = String(Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.11))
                    for (var row = 0; row < root.gridRows; row++) {
                      for (var column = 0; column < root.gridColumns; column++) {
                        var x = edge + column * (cellWidth + gap)
                        var y = edge + row * (cellHeight + gap)
                        context.fillRect(x, y, cellWidth, cellHeight)
                        context.strokeRect(x + 0.75, y + 0.75, cellWidth - 1.5, cellHeight - 1.5)
                      }
                    }
                  }
                  Connections {
                    target: root
                    function onGridRowsChanged() { layoutCanvas.requestPaint() }
                    function onGridColumnsChanged() { layoutCanvas.requestPaint() }
                    function onGapSizeChanged() { layoutCanvas.requestPaint() }
                    function onEdgeMarginChanged() { layoutCanvas.requestPaint() }
                  }
                }

                Item {
                  id: freeEditor
                  visible: root.editorMode
                  anchors.fill: parent
                  anchors.margins: 8
                  clip: true

                  Repeater {
                    model: root.freeZones
                    Rectangle {
                      id: zoneCard
                      required property int index
                      required property var modelData
                      x: modelData.x * freeEditor.width
                      y: modelData.y * freeEditor.height
                      width: modelData.w * freeEditor.width
                      height: modelData.h * freeEditor.height
                      radius: 7
                      color: Qt.rgba(Color.accent.r, Color.accent.g, Color.accent.b, root.selectedZone === index ? 0.28 : 0.14)
                      border.width: root.selectedZone === index ? 2 : 1
                      border.color: Color.accent

                      Text {
                        anchors.centerIn: parent
                        text: zoneCard.index + 1
                        color: root.foreground
                        font.pixelSize: 18
                        font.bold: true
                      }

                      MouseArea {
                        id: zoneMove
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.SizeAllCursor
                        drag.target: zoneCard
                        drag.minimumX: 0
                        drag.minimumY: 0
                        drag.maximumX: freeEditor.width - zoneCard.width
                        drag.maximumY: freeEditor.height - zoneCard.height
                        onPressed: root.selectedZone = zoneCard.index
                        onReleased: root.updateZone(zoneCard.index, zoneCard.x / freeEditor.width, zoneCard.y / freeEditor.height, zoneCard.width / freeEditor.width, zoneCard.height / freeEditor.height)
                      }

                      Rectangle {
                        width: 17
                        height: 17
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        radius: 4
                        color: Color.accent
                        z: 3
                        Text { anchors.centerIn: parent; text: "↘"; color: Color.background; font.pixelSize: 11; font.bold: true }
                        MouseArea {
                          anchors.fill: parent
                          cursorShape: Qt.SizeFDiagCursor
                          property real startX: 0
                          property real startY: 0
                          property real startWidth: 0
                          property real startHeight: 0
                          onPressed: function(mouse) {
                            root.selectedZone = zoneCard.index
                            var point = mapToItem(freeEditor, mouse.x, mouse.y)
                            startX = point.x
                            startY = point.y
                            startWidth = zoneCard.width
                            startHeight = zoneCard.height
                          }
                          onPositionChanged: function(mouse) {
                            if (!pressed) return
                            var point = mapToItem(freeEditor, mouse.x, mouse.y)
                            zoneCard.width = root.clamp(startWidth + point.x - startX, freeEditor.width * 0.05, freeEditor.width - zoneCard.x)
                            zoneCard.height = root.clamp(startHeight + point.y - startY, freeEditor.height * 0.05, freeEditor.height - zoneCard.y)
                          }
                          onReleased: root.updateZone(zoneCard.index, zoneCard.x / freeEditor.width, zoneCard.y / freeEditor.height, zoneCard.width / freeEditor.width, zoneCard.height / freeEditor.height)
                        }
                      }
                    }
                  }
                }
              }

              Item {
                visible: !root.editorMode
                anchors.left: previewFrame.right
                anchors.leftMargin: 6
                anchors.verticalCenter: previewFrame.verticalCenter
                width: 34
                height: previewFrame.height
                PanelSlider {
                  anchors.centerIn: parent
                  width: parent.height - 16
                  bar: root.bar
                  minimum: 1; maximum: 6; step: 1; integer: true; tickCount: 6
                  value: root.gridRows
                  rotation: -90
                  onMoved: function(value) { root.gridRows = Math.round(value) }
                  onReleased: function(value) { root.gridRows = Math.round(value) }
                }
              }

              PanelSlider {
                visible: !root.editorMode
                anchors.left: previewFrame.left
                anchors.right: previewFrame.right
                anchors.top: previewFrame.bottom
                anchors.topMargin: 5
                bar: root.bar
                minimum: 1; maximum: 6; step: 1; integer: true; tickCount: 6
                value: root.gridColumns
                onMoved: function(value) { root.gridColumns = Math.round(value) }
                onReleased: function(value) { root.gridColumns = Math.round(value) }
              }
            }

            Flow {
              width: parent.width
              spacing: 7
              ActionButton {
                visible: !root.editorMode
                label: "Apply " + root.gridColumns + " × " + root.gridRows
                buttonWidth: 142
                emphasized: true
                action: function() { root.run(["grid", String(root.gridRows), String(root.gridColumns), String(root.gapSize), String(root.edgeMargin), root.selectedMonitor]) }
              }
              ActionButton { visible: !root.editorMode; label: "Main left"; buttonWidth: 126; action: function() { root.run(["layout", "main-left", root.selectedMonitor]) } }
              ActionButton { visible: !root.editorMode; label: "Main right"; buttonWidth: 126; action: function() { root.run(["layout", "main-right", root.selectedMonitor]) } }
              ActionButton { visible: root.editorMode; label: "+ Add zone"; buttonWidth: 116; action: function() { root.addZone() } }
              ActionButton { visible: root.editorMode; label: "Remove zone"; buttonWidth: 126; action: function() { root.removeZone() } }
              ActionButton { visible: root.editorMode; label: "Reset"; buttonWidth: 86; action: function() { root.resetZones() } }
              ActionButton {
                visible: root.editorMode
                label: "Apply zones"
                buttonWidth: 126
                emphasized: true
                action: function() { root.run(["custom", JSON.stringify(root.freeZones), String(root.gapSize), String(root.edgeMargin), root.selectedMonitor]) }
              }
            }

            SectionTitle { label: "PLACEMENT MEMORY" }
            Flow {
              width: parent.width
              spacing: 7
              ActionButton { label: "Save placement"; buttonWidth: 142; action: function() { root.run(["save", "default"]) } }
              ActionButton { label: "Restore placement"; buttonWidth: 142; action: function() { root.run(["restore", "default"]) } }
              ActionButton { label: "Rotate apps"; buttonWidth: 120; action: function() { root.run(["rotate", root.selectedMonitor]) } }
            }
          }

          Rectangle {
            width: Math.floor((parent.width - 18) * 0.43)
            height: modeControls.implicitHeight + 28
            radius: 12
            color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.045)
            border.width: 1
            border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.16)

            Column {
              id: modeControls
              x: 14
              y: 14
              width: parent.width - 28
              spacing: 10

              SectionTitle { label: "CURRENT WINDOW MODE" }
              Text {
                text: root.displayStatus.modeLabel || "Checking…"
                color: Color.accent
                font.pixelSize: 18
                font.bold: true
              }
              Text {
                text: root.displayStatus.windows + " apps  ·  " + root.displayStatus.tiled + " tiled  ·  " + root.displayStatus.floating + " floating"
                color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.68)
                font.pixelSize: 11
              }

              Flow {
                width: parent.width
                spacing: 7
                ActionButton { label: "Dwindle tiling"; buttonWidth: 154; enabled: !actionProcess.running; emphasized: root.displayStatus.mode === "dwindle"; action: function() { root.run(["tile", root.selectedMonitor]) } }
                ActionButton { label: "Scrolling tiling"; buttonWidth: 154; enabled: !actionProcess.running; emphasized: root.displayStatus.mode === "scrolling"; action: function() { root.run(["scrolling", root.selectedMonitor]) } }
              }
              Row {
                spacing: 8
                ActionButton { label: "Free workspace"; buttonWidth: 154; enabled: !actionProcess.running; emphasized: root.displayStatus.mode === "free"; action: function() { root.run(["float-all", root.selectedMonitor]) } }
              }
              Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: root.displayStatus.mode === "scrolling"
                  ? "Scrolling uses a horizontal strip, including off-screen columns. Previous / Next brings apps into view. Choose Dwindle to fit tiles on-screen."
                  : "Dwindle fits tiled apps on-screen. Free allows manual placement. Mode buttons select a mode; they never toggle it."
                color: root.foreground
                font.pixelSize: 11
              }
              Flow {
                width: parent.width
                visible: root.displayStatus.mode === "scrolling"
                spacing: 8
                ActionButton { label: "← Previous app"; buttonWidth: 154; action: function() { root.run(["scroll-focus", "left", root.selectedMonitor]) } }
                ActionButton { label: "Next app →"; buttonWidth: 154; action: function() { root.run(["scroll-focus", "right", root.selectedMonitor]) } }
              }
              Flow {
                width: parent.width
                spacing: 7
                ActionButton { label: "Float active app"; buttonWidth: 154; action: function() { root.run(["toggle-float"]) } }
                ActionButton { label: "Toggle app stack"; buttonWidth: 154; action: function() { root.run(["stack"]) } }
              }

              Rectangle { width: parent.width; height: 1; color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.14) }
              SectionTitle { label: "LAYOUT SPACING" }
              Text { text: "Between windows  ·  " + root.gapSize + " px"; color: root.foreground; font.pixelSize: 12 }
              PanelSlider {
                width: parent.width
                bar: root.bar
                minimum: 0; maximum: 32; step: 1; integer: true; tickCount: 9
                value: root.gapSize
                onMoved: function(value) { root.gapSize = Math.round(value) }
                onReleased: function(value) { root.gapSize = Math.round(value); root.run(["spacing", String(root.gapSize), String(root.edgeMargin), root.selectedMonitor]) }
              }
              Text { text: "Desktop border  ·  " + root.edgeMargin + " px"; color: root.foreground; font.pixelSize: 12 }
              PanelSlider {
                width: parent.width
                bar: root.bar
                minimum: 0; maximum: 32; step: 1; integer: true; tickCount: 9
                value: root.edgeMargin
                onMoved: function(value) { root.edgeMargin = Math.round(value) }
                onReleased: function(value) { root.edgeMargin = Math.round(value); root.run(["spacing", String(root.gapSize), String(root.edgeMargin), root.selectedMonitor]) }
              }

              Rectangle { width: parent.width; height: 1; color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.14) }
              SectionTitle { label: "QUICK DRAG" }
              Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: "Hold SHIFT + left-drag to pull an app out of tiling and move it freely."
                color: root.foreground
                font.pixelSize: 12
              }
            }
          }
        }
      }
      }
    }
  }
}
