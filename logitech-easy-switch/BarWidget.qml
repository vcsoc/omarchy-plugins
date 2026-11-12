import QtQuick
import Quickshell
import qs.Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "logitech-easy-switch"

  readonly property var easySwitch: bar && bar.shell ? bar.shell.serviceFor("logitech-easy-switch") : null
  readonly property var status: easySwitch ? easySwitch.status : ({ installed: false, configured: false, online: false, hosts: [] })
  property bool popupOpen: false

  function close() { popupOpen = false }
  function statusText() {
    if (!status.installed) return "Solaar is not installed"
    if (!status.configured) return "Setup required"
    if (!status.online) return status.error || "Devices are offline"
    for (var i = 0; i < status.hosts.length; i++) if (status.hosts[i].active) return status.hosts[i].host
    return "Channels differ"
  }

  implicitWidth: widgetButton.implicitWidth
  implicitHeight: widgetButton.implicitHeight

  WidgetButton {
    id: widgetButton
    anchors.fill: parent
    bar: root.bar
    text: "󰌌  " + root.statusText()
    tooltipText: "Logitech Easy-Switch\n" + root.statusText()
    horizontalMargin: 8.75
    verticalPadding: 8.75
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.MiddleButton && root.easySwitch) root.easySwitch.refresh()
      else root.popupOpen = !root.popupOpen
    }
  }

  PopupCard {
    id: popup
    anchorItem: widgetButton
    bar: root.bar
    owner: root
    open: root.popupOpen
    contentWidth: popup.fittedContentWidth(Style.space(360))
    contentHeight: popup.fittedContentHeight(contentColumn.implicitHeight)

    Column {
      id: contentColumn
      anchors.fill: parent
      spacing: Style.space(12)

      Row {
        width: parent.width
        spacing: Style.space(10)

        Text {
          text: "󰌌"
          color: root.bar.foreground
          font.family: root.bar.fontFamily
          font.pixelSize: Style.font.displayLarge
          anchors.verticalCenter: parent.verticalCenter
        }

        Column {
          width: parent.width - Style.space(54)
          spacing: Style.space(2)

          Text {
            width: parent.width
            text: "LOGITECH EASY-SWITCH"
            color: root.bar.foreground
            font.family: root.bar.fontFamily
            font.pixelSize: Style.font.title
            font.bold: true
            font.letterSpacing: 1
          }
          Text {
            width: parent.width
            text: root.statusText()
            color: Qt.darker(root.bar.foreground, 1.45)
            font.family: root.bar.fontFamily
            font.pixelSize: Style.font.caption
            elide: Text.ElideRight
          }
        }
      }

      PanelSeparator { foreground: root.bar.foreground }

      Column {
        visible: root.status.configured === true
        width: parent.width
        spacing: Style.space(5)

        Repeater {
          model: root.status.hosts || []

          BorderSurface {
            required property var modelData
            width: parent.width
            height: Style.space(44)
            radius: Style.cornerRadius
            color: modelData.active ? Style.selectedFillFor(root.bar.foreground, Color.accent) : "transparent"
            borderSpec: modelData.active ? Border.controlSpec("normal", root.bar.foreground, Color.accent) : Border.none()

            Row {
              anchors.fill: parent
              anchors.leftMargin: Style.space(10)
              anchors.rightMargin: Style.space(10)
              spacing: Style.space(8)

              Text {
                text: String(modelData.keyboardChannel + 1)
                color: root.bar.foreground
                font.family: root.bar.fontFamily
                font.pixelSize: Style.font.subtitle
                font.bold: true
                width: Style.space(24)
                anchors.verticalCenter: parent.verticalCenter
                horizontalAlignment: Text.AlignHCenter
              }
              Text {
                text: modelData.host
                textFormat: Text.PlainText
                color: root.bar.foreground
                font.family: root.bar.fontFamily
                font.pixelSize: Style.font.body
                font.bold: modelData.active
                width: parent.width - Style.space(70)
                elide: Text.ElideRight
                anchors.verticalCenter: parent.verticalCenter
              }
              Text {
                text: modelData.active ? "●" : "›"
                color: modelData.active ? Color.accent : Qt.darker(root.bar.foreground, 1.5)
                font.family: root.bar.fontFamily
                font.pixelSize: Style.font.body
                anchors.verticalCenter: parent.verticalCenter
              }
            }

            MouseArea {
              anchors.fill: parent
              enabled: root.easySwitch && !root.easySwitch.busy && !modelData.active
              hoverEnabled: true
              cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
              onClicked: root.easySwitch.switchHost(modelData.keyboardChannel + 1)
            }
          }
        }
      }

      Text {
        visible: root.status.configured === true && root.status.online === true
        width: parent.width
        text: (root.status.keyboard ? root.status.keyboard.name + "  " + (root.status.keyboard.battery || "") : "")
          + "\n" + (root.status.mouse ? root.status.mouse.name + "  " + (root.status.mouse.battery || "") : "")
        textFormat: Text.PlainText
        color: Qt.darker(root.bar.foreground, 1.45)
        font.family: root.bar.fontFamily
        font.pixelSize: Style.font.caption
      }

      Text {
        visible: root.easySwitch && root.easySwitch.lastMessage !== ""
        width: parent.width
        text: root.easySwitch ? root.easySwitch.lastMessage : ""
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        color: Qt.darker(root.bar.foreground, 1.35)
        font.family: root.bar.fontFamily
        font.pixelSize: Style.font.caption
      }

      Row {
        anchors.right: parent.right
        spacing: Style.space(8)

        Button {
          text: root.status.configured ? "Reconfigure" : "Configure"
          foreground: root.bar.foreground
          enabled: root.status.installed && root.easySwitch && !root.easySwitch.busy
          opacity: enabled ? 1.0 : 0.45
          onClicked: root.easySwitch.configure()
        }
        Button {
          text: "Open Solaar"
          foreground: root.bar.foreground
          enabled: root.status.installed && root.easySwitch
          opacity: enabled ? 1.0 : 0.45
          onClicked: root.easySwitch.openSolaar()
        }
      }
    }
  }
}
