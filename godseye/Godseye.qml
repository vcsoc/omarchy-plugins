import QtQuick
import Quickshell
import Quickshell.Io

Item {
  id: root

  property var shell: null
  property var manifest: null
  property bool opened: false
  readonly property string helper: String(Qt.resolvedUrl("godseye.py")).replace("file://", "")

  function open(payloadJson) {
    opened = true
    if (!launchProcess.running) {
      launchProcess.command = ["python3", helper, "launch"]
      launchProcess.running = true
    }
  }

  function close() { opened = false }
  function dismiss() {
    opened = false
    if (shell && typeof shell.hide === "function") shell.hide((manifest && manifest.id) || "godseye")
  }
  function toggle() { open("{}") }

  Process {
    id: launchProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var result = JSON.parse(String(text || "{}"))
          if (result.error) console.warn("Godseye: " + result.error)
        } catch (error) {
          console.warn("Godseye: could not read launcher response")
        }
      }
    }
    onExited: function(code) { root.dismiss() }
  }
}
