.pragma library

// dbus-monitor falls back to ordinary signal subscriptions on systems that
// forbid BecomeMonitor. Consume only the boolean belonging to a known signal.
function consume(line, pending) {
  var value = String(line).trim()
  if (value.indexOf("signal ") === 0) {
    var manager = /path=\/org\/freedesktop\/login1;/.test(value)
      && /interface=org\.freedesktop\.login1\.Manager;/.test(value)
    var member = /member=(PrepareForSleep|PrepareForShutdown)\s*$/.exec(value)
    return { pending: manager && member ? member[1] : "", event: null }
  }
  if (!pending) return { pending: "", event: null }
  if (value !== "boolean true" && value !== "boolean false")
    return { pending: "", event: null }
  return {
    pending: "",
    event: { kind: pending === "PrepareForSleep" ? "sleep" : "shutdown",
             active: value === "boolean true" }
  }
}
