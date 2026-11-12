import QtQuick
import QtQuick.Controls
import QtQuick.Window

// Independent, ordinary window. Never imports Service.qml, PAM or session-lock.
Window {
    id: previewWindow
    width: 1000; height: 680
    minimumWidth: 320; minimumHeight: 300
    visible: true
    title: "Stillveil · VISUAL PREVIEW ONLY · not locked"
    color: "#141a24"
    LockFace {
        id: face
        anchors.fill: parent
        anchors.topMargin: 44
        preview: true
        userName: "Preview user"
        inputEnabled: false
        loadBackground: true
        // Only synthetic data is used. Password entry stays disabled.
        promptVisible: statePicker.currentIndex !== 0
        authenticatingPassword: statePicker.currentIndex === 2
        failureMessage: statePicker.currentIndex === 3 ? "Authentication failed (demo)" : ""
    }
    Rectangle {
        anchors.top: parent.top; width: parent.width; height: 44; color: "#263749"
        Text { anchors.left: parent.left; anchors.leftMargin: 12; anchors.verticalCenter: parent.verticalCenter; color: "white"; text: "PREVIEW — NOT LOCKED"; font.pixelSize: 12 }
        ComboBox {
            id: statePicker
            anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
            width: 150
            model: ["Idle", "Password", "Verifying", "Failure"]
        }
    }
    Shortcut { sequence: "Escape"; onActivated: Qt.quit() }
    onClosing: Qt.quit()
}
