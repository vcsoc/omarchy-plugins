import QtQuick
import QtQuick.Controls
import QtQuick.Effects

// Presentation only. No PAM, IPC, process execution, or lock/unlock capability.
FocusScope {
    id: face
    property string userName: ""
    property var avatarCandidates: []
    property string backgroundPath: ""
    property int backgroundVersion: 0
    property bool loadBackground: false
    property bool inputEnabled: false
    property bool authenticatingPassword: false
    property bool fingerprintConfigured: false
    property string failureMessage: ""
    property string passwordText: ""
    property bool promptVisible: false
    property bool preview: false
    property date now: new Date()
    property int avatarIndex: 0
    readonly property real uiScale: Math.min(1, height / 600, width / 380)

    signal submitPassword(string password)
    signal passwordTextEdited(string password)
    signal clearFailureRequested()
    signal wakeRequested()

    function fileUrl(path) {
        return path ? "file://" + encodeURIComponent(path).replace(/%2F/g, "/") : ""
    }
    function reveal(initialText) {
        if (!inputEnabled || authenticatingPassword) return
        promptVisible = true
        if (initialText) passwordTextEdited(initialText)
        Qt.callLater(function() {
            if (inputEnabled && promptVisible && !authenticatingPassword) entry.forceActiveFocus()
        })
    }
    function cancelEntry() {
        if (authenticatingPassword) return
        passwordTextEdited("")
        clearFailureRequested()
        promptVisible = false
        forceActiveFocus()
    }
    function attempt() {
        if (inputEnabled && !authenticatingPassword && passwordText.length > 0) {
            wakeRequested()
            submitPassword(passwordText)
        }
    }
    onInputEnabledChanged: {
        if (inputEnabled) {
            if (!promptVisible) entry.focus = false
            forceActiveFocus()
        } else { entry.focus = false; promptVisible = false; passwordTextEdited("") }
    }
    onPromptVisibleChanged: {
        if (!promptVisible) {
            entry.focus = false
            if (inputEnabled) forceActiveFocus()
        }
    }
    onAuthenticatingPasswordChanged: {
        if (!authenticatingPassword && inputEnabled && promptVisible)
            Qt.callLater(function() {
                if (inputEnabled && promptVisible && !authenticatingPassword) entry.forceActiveFocus()
            })
    }
    onAvatarCandidatesChanged: avatarIndex = 0
    focus: inputEnabled
    Keys.onPressed: function(event) {
        if (!inputEnabled) return
        wakeRequested()
        if (event.key === Qt.Key_Escape) { cancelEntry(); event.accepted = true }
        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            if (promptVisible) attempt(); else reveal("")
            event.accepted = true
        } else if (!promptVisible && event.key === Qt.Key_Space) {
            reveal(""); event.accepted = true
        } else if (!promptVisible && event.text.length && !(event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))) {
            reveal(event.text); event.accepted = true
        }
    }
    Timer {
        interval: 1000; repeat: true; running: face.visible && face.loadBackground
        onTriggered: face.now = new Date()
    }
    Rectangle { anchors.fill: parent; color: "#141a24" }
    Image {
        id: wallpaper
        anchors.fill: parent
        source: face.loadBackground && face.backgroundPath ? face.fileUrl(face.backgroundPath) + "?v=" + face.backgroundVersion : ""
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        cache: false
        visible: false
        sourceSize.width: Math.min(1920, face.width)
        sourceSize.height: Math.min(1200, face.height)
    }
    MultiEffect {
        anchors.fill: parent; source: wallpaper
        visible: wallpaper.status === Image.Ready
        blurEnabled: true; blur: 0.85; blurMax: 32; saturation: -0.15
    }
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: "#40101822" }
            GradientStop { position: 0.6; color: "#60101822" }
            GradientStop { position: 1; color: "#d0101822" }
        }
    }
    MouseArea {
        anchors.fill: parent
        enabled: face.inputEnabled
        onPressed: { face.wakeRequested(); face.reveal("") }
    }
    Item {
        id: stage
        anchors.centerIn: parent
        width: face.width / Math.max(0.1, face.uiScale)
        height: face.height / Math.max(0.1, face.uiScale)
        scale: face.uiScale
        Column {
            anchors.top: parent.top; anchors.topMargin: 56
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 4
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatDateTime(face.now, "dddd, MMMM d")
                color: "#d5dfeb"; font.pixelSize: 17; font.letterSpacing: 1
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatDateTime(face.now, "HH:mm")
                color: "#f5f8fc"; font.pixelSize: 100; font.weight: Font.DemiBold
            }
        }
        Column {
            id: identity
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom; anchors.bottomMargin: 60
            width: Math.min(360, stage.width - 48)
            spacing: 14
            Item {
                width: 88; height: 88; anchors.horizontalCenter: parent.horizontalCenter
                Rectangle { anchors.fill: parent; radius: 44; color: "#233444"; border.color: "#70869b" }
                Image {
                    id: avatar
                    anchors.fill: parent; anchors.margins: 3
                    source: face.avatarIndex < face.avatarCandidates.length ? face.fileUrl(face.avatarCandidates[face.avatarIndex]) : ""
                    fillMode: Image.PreserveAspectCrop; asynchronous: true; visible: false
                    sourceSize: Qt.size(176, 176)
                    onStatusChanged: if (status === Image.Error && face.avatarIndex < face.avatarCandidates.length) face.avatarIndex++
                }
                Item {
                    id: roundMask; anchors.fill: avatar; visible: false; layer.enabled: true
                    Rectangle { anchors.fill: parent; radius: width / 2; color: "white" }
                }
                MultiEffect {
                    anchors.fill: avatar; source: avatar; visible: avatar.status === Image.Ready
                    maskEnabled: true; maskSource: roundMask
                }
                Text {
                    anchors.centerIn: parent; visible: avatar.status !== Image.Ready
                    text: face.userName ? face.userName.charAt(0).toUpperCase() : "•"
                    color: "#e2eaf3"; font.pixelSize: 34; font.weight: Font.Medium
                }
            }
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
                text: face.userName; color: "#f0f5fb"; font.pixelSize: 21; font.weight: Font.Medium
            }
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter
                visible: !face.promptVisible
                text: face.preview ? "Visual preview — not locked" : "Click or start typing to unlock"
                color: "#c3cfdd"; font.pixelSize: 13
            }
            Rectangle {
                objectName: "passwordCard"
                width: parent.width; height: 48; radius: 24
                visible: face.promptVisible
                color: "#c0101822"; border.color: face.failureMessage ? "#f4a9a9" : "#748a9f"
                TextField {
                    id: entry; objectName: "passwordEntry"
                    anchors.left: parent.left; anchors.leftMargin: 16
                    anchors.right: submit.left; anchors.verticalCenter: parent.verticalCenter
                    height: parent.height
                    enabled: face.inputEnabled && !face.authenticatingPassword
                    echoMode: TextInput.Password; passwordMaskDelay: 0
                    inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                    placeholderText: face.preview ? "Preview only" : "Password"
                    placeholderTextColor: "#b4c2d2"; color: "#ffffff"
                    font.pixelSize: 15; selectByMouse: false
                    background: Item {}
                    text: face.passwordText
                    Accessible.name: "Login password"
                    onTextEdited: { face.passwordTextEdited(text); face.clearFailureRequested() }
                    Keys.onPressed: function(event) {
                        face.wakeRequested()
                        if (event.key === Qt.Key_Escape) { face.cancelEntry(); event.accepted = true }
                        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                            face.attempt(); event.accepted = true
                        }
                    }
                }
                Button {
                    id: submit; objectName: "submitButton"
                    anchors.right: parent.right; anchors.rightMargin: 5; anchors.verticalCenter: parent.verticalCenter
                    width: 38; height: 38
                    enabled: face.inputEnabled && !face.authenticatingPassword && face.passwordText.length > 0
                    text: face.authenticatingPassword ? "…" : "→"
                    Accessible.name: "Unlock session"
                    contentItem: Text { text: submit.text; color: "#eef5ff"; font.pixelSize: 24; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    background: Rectangle { radius: 19; color: submit.down ? "#536c85" : "#354c63" }
                    onClicked: face.attempt()
                }
            }
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                text: face.failureMessage || (face.authenticatingPassword ? "Verifying…" : (face.fingerprintConfigured && !face.preview ? "Fingerprint authentication available" : ""))
                visible: text.length > 0
                color: face.failureMessage ? "#ffc3bc" : "#c3cfdd"; font.pixelSize: 13
                textFormat: Text.PlainText
            }
        }
    }
}
