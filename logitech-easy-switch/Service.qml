import QtQuick
import Quickshell
import Quickshell.Io

Item {
  id: root

  property var shell: null
  property var status: ({ installed: false, configured: false, running: false, online: false, hosts: [], error: "Loading…" })
  property bool busy: false
  property string lastMessage: ""
  readonly property string helper: String(Qt.resolvedUrl("easy_switch.py")).replace("file://", "")

  function refresh() {
    if (statusProcess.running) return
    statusProcess.command = ["python3", helper, "status", "--json"]
    statusProcess.running = true
  }

  function configure() {
    if (configureProcess.running) return
    busy = true
    lastMessage = "Discovering devices…"
    configureProcess.command = ["python3", helper, "configure", "--json"]
    configureProcess.running = true
  }

  function switchHost(channel) {
    if (switchProcess.running) return
    busy = true
    lastMessage = "Switching to channel " + channel + "…"
    switchProcess.command = ["python3", helper, "switch", String(channel), "--json"]
    switchProcess.running = true
  }

  function openSolaar() {
    openProcess.command = ["uwsm-app", "--", "solaar", "--window=show"]
    openProcess.running = true
  }

  function startSolaar() {
    if (solaarProcess.running) return
    solaarProcess.command = ["bash", "-lc", "command -v solaar >/dev/null && (pgrep -f '^/usr/bin/python.* /usr/bin/solaar --window=(hide|show)$' >/dev/null || exec solaar --window=hide)"]
    solaarProcess.running = true
  }

  function restartSolaar() {
    if (stopProcess.running) return
    stopProcess.command = ["bash", "-lc", "pkill -f '^/usr/bin/python.* /usr/bin/solaar --window=(hide|show)$' || true"]
    stopProcess.running = true
  }

  Component.onCompleted: {
    startSolaar()
    refreshDelay.start()
  }

  Timer {
    id: refreshDelay
    interval: 1800
    onTriggered: root.refresh()
  }

  Timer {
    interval: 20000
    repeat: true
    running: true
    onTriggered: root.refresh()
  }

  Process {
    id: solaarProcess
    stderr: StdioCollector {
      onStreamFinished: if (String(text || "").indexOf("ERROR") !== -1) root.lastMessage = String(text).trim()
    }
  }

  Process {
    id: statusProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          root.status = JSON.parse(String(text || "{}"))
        } catch (error) {
          root.status = { installed: false, configured: false, running: false, online: false, hosts: [], error: "Invalid status response" }
        }
      }
    }
  }

  Process {
    id: configureProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var response = JSON.parse(String(text || "{}"))
          root.lastMessage = response.error || "Configured"
        } catch (error) {
          root.lastMessage = "Configuration failed"
        }
      }
    }
    onExited: function(exitCode) {
      root.busy = false
      if (exitCode === 0) root.restartSolaar()
      else root.refresh()
    }
  }

  Process {
    id: stopProcess
    onExited: function(exitCode) { solaarRestartDelay.restart() }
  }

  Timer {
    id: solaarRestartDelay
    interval: 500
    onTriggered: {
      root.startSolaar()
      refreshDelay.restart()
    }
  }

  Process {
    id: switchProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var response = JSON.parse(String(text || "{}"))
          root.lastMessage = response.error || ("Switched to " + (response.host || "selected host"))
        } catch (error) {
          root.lastMessage = "Switch failed"
        }
      }
    }
    onExited: function(exitCode) {
      root.busy = false
      refreshDelay.restart()
    }
  }

  Process { id: openProcess }

  IpcHandler {
    target: "logitech-easy-switch"
    function status(): string { return JSON.stringify(root.status) }
    function refresh(): string { root.refresh(); return "ok" }
    function configure(): string { root.configure(); return "ok" }
    function switchHost(channel: int): string { root.switchHost(channel); return "ok" }
    function open(): string { root.openSolaar(); return "ok" }
  }
}
