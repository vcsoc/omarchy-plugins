import QtQuick
import Quickshell

// Omarchy's native Service.qml contract; all authentication stays in that service.
LockFace {
    property int failedAttempts: 0
    readonly property string home: Quickshell.env("HOME") || ""
    userName: Quickshell.env("USER") || Quickshell.env("LOGNAME") || ""
    avatarCandidates: [
        "/var/lib/AccountsService/icons/" + userName,
        home + "/.face",
        home + "/.face.icon"
    ]
}
