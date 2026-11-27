# Local validation - 0.9.0

- GTK tests exercise the bulk toggle, row activation, and context-menu actions,
  including keeping the menu and its target intact across live sorting.

## Earlier validation - 0.8.0

- All 65 tests passed with GTK display tests enabled. Branch tests cover
  collapsing descendants, restoring nested state, live model updates, sorting,
  mode changes, search, PID reuse, and clearing a hidden task selection.

## Earlier validation - 0.7.0

- All 63 tests passed with GTK display tests enabled, including sibling sorting,
  ancestor-preserving search, owner filtering, pinning, reparenting, and PID reuse.
- A display-backed smoke check from the installed release opened the Dashboard
  in tree mode, rendered visible branch guides, and verified 772 child links
  across 774 live process rows.

## Earlier validation — 0.6.0

Historical contributor tooltips:

- Full suite: 48 tests discovered, 45 passed, 3 display opt-ins skipped. The
  focused attribution suite was also run with GTK enabled: all 9 tests passed.
- Tested frozen historical names/values, top-five bounds, timestamp hit-testing,
  empty/pause gaps, metadata eviction/clear, actual GTK Chart tooltip callbacks,
  DRM duplicate descriptors, PID reuse rejection, counter resets and unsupported
  NVIDIA counters. No user process was terminated by these new tests.
- An unmapped real GTK dashboard ran with live polling for eight seconds,
  collecting eight system samples and GPU history without sampler/render errors.
  This did not open a desktop window or invoke task/VM controls.
- Live AMD DRM attribution returned named application engine-time contributors
  after its baseline sample. Local NVIDIA pmon exposed VRAM owners but returned
  unavailable per-process SM counters; tooltips explicitly preserve that limit.
- Two combined GPU/device/attribution probes took approximately 0.25–0.26 seconds
  each here. They execute in the existing bounded GPU worker lane, not on hover
  or the UI thread. This is not a long-duration performance qualification.
- Real pointer-driven popup placement and broad driver/hardware coverage are
  not established by the callback and geometry tests. Contributors are partial
  sampled evidence, not proof that one application caused an aggregate peak.

## Earlier validation — 0.5.0

Tested on this laptop (Linux / Hyprland, GTK 4.22, Python 3.14, 16 logical CPUs).

- 39 SyObs tests passed, including display-backed selection, scrolling, stale-action and confirmation-cancellation checks.
- Polling tests cover blocked GPU reads, bounded concurrent refresh requests, pause/in-flight cancellation, one-shot refresh while paused, sample failure/recovery and late callbacks after close.
- Task termination is exercised against a disposable test-owned child only. VM destructive commands are mocked; no existing user task or VM was stopped during validation.
- A 61-second navigation/filtering soak delivered 60 task samples with no recorded sampling/display errors. Pause, one-shot refresh, resume and close checks passed afterward.
- During that soak, CPU averaged 17.61% of one logical core (about 1.10% of the machine's 16-core capacity). RSS ended at 200.3 MiB, 4.6 MiB above the warmed initial measurement. These are short-run observations, not leak or uptime guarantees.
- A separate steady task-view run averaged 16.4% of one core (about 1.03% total capacity), with 196.5 MiB RSS.
- The responsive window reported 951×519, matching the compositor allocation rather than drawing off-screen. Its measured minimum width was 358 logical pixels. Narrow layouts collapse navigation and secondary strip metrics; tables can scroll horizontally and graphs wrap.
- NVIDIA RTX 2060 and AMD Radeon counters were read on this machine. GPU/VM availability and permissions vary by host.

This is locally validated operator software. It has **not** undergone an independent security audit, safety certification, long-duration uptime qualification, or a broad multi-platform test campaign. Do not treat it as a certified mission-critical controller or rely on it for automatic recovery; it performs no automatic remediation.
