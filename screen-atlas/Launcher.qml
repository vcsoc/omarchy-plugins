import QtQuick
import Quickshell.Io
Item {
  id: root
  property var shell: null
  property var manifest: null
  property bool opened: false
  function open(payload) { if (!process.running) process.running = true }
  function close() { opened = false }
  function toggle() { open("{}") }
  Process {
    id: process
    command: ["python3", decodeURIComponent(String(Qt.resolvedUrl("app.py")).replace("file://", ""))]
    stderr: StdioCollector { onStreamFinished: if (text) console.warn(text) }
    onExited: function(code) { if (code !== 0) console.warn("Launcher exited: " + code) }
  }
}
