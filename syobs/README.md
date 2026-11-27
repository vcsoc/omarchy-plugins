# SyObs

A Task Manager-style dashboard for quickly finding CPU and memory hogs, inspecting running applications, and explicitly stopping your own tasks. Includes six live performance graphs.

Independent Omarchy plugin, release **0.9.0**. Uses a standalone GTK4 application launched from an Omarchy bar widget; it does not depend on other plugins in this repository.

## Install

```bash
cd syobs
./install.sh
```

Requires Omarchy with third-party plugins, Python 3.11+, `python-gobject`, `python-cairo` and `gtk4`.
Additional requirements: Linux /proc and /sys.
The installer checks GTK and validates the manifest. It does not install system packages or alter Hyprland bindings. It backs up `~/.config/hypr/hyprland.lua` and adds a narrowly scoped, removable SyObs window rule: float at 1280×880, horizontally centered, 64 logical pixels below the top of the monitor. The rule is validated with `hyprctl reload` / `hyprctl configerrors`; a failed validation restores the original. SyObs also floats its own window as a fallback when started without the installer. The tools required by individual actions must already be installed; missing tools are reported in the UI.

## Use

Click **SyObs** in the bar, or run:

```bash
omarchy-shell shell toggle syobs '{}'
# Also usable without installing the shell integration:
python3 app.py
```

### Quick diagnosis (default Dashboard page)

- **Dashboard** is the first/default page: tasks on the left, System and Graphics charts stacked on the right, with a draggable divider. On Omarchy, SyObs opens floating near the top bar, centered horizontally; the navigation rail starts collapsed. Use its top button to expand/collapse it.
- Hover recorded chart samples to highlight matching live tasks in gold without changing the selected action target. Matching uses PID plus process start time, including grouped members. Network attribution is unavailable; temperature/load highlights are concurrent CPU contributors, not proof of cause. Exited or filtered-out tasks cannot be highlighted.
- Right-click any task cell for **View details**, branch actions (for parents), pinning, and process controls: **Pause** (SIGSTOP), **Resume** (SIGCONT, for stopped tasks), and **Kill** (SIGKILL). Actions require confirmation, fresh data and ownership checks; protected/other-user tasks remain read-only. Paused tasks retain locks/resources, so avoid pausing desktop/session components.

- A compact resource strip replaces the large cards. Navigation is on the left: **Dashboard**, **Tasks**, **System**, **Graphics**, **Virtual machines**. Narrow tiled windows prioritize CPU, memory and GPU in the strip; full readings remain on their respective pages. GPU shows the busiest readable device; click it to open per-device graphs. Click **CPU** or **Memory** to put the biggest consumers at the top. The banner calls out the largest CPU/memory consumers, high temperature and swap usage.
- **Process tree** is the default on Dashboard and Tasks. Each readable process has its own row; branch guides connect children to their sampled parent, even across different executables. Sorting reorders siblings without breaking branches. Click the arrow beside a parent or double-click its row to expand or collapse its descendants. Use the icon beside **Only my tasks** to collapse or expand all branches in the current view. Branches start expanded and keep their state through refreshes and sorting. Search opens matching paths temporarily; clearing the search restores your previous view. **Only my tasks** still hides other users' processes. Pinning adds a shortcut at the top without moving the process out of its branch.
- Switch to **Applications (grouped)** to combine related same-executable processes, or to **Individual processes** to rank all PIDs in one flat list. In the tree, task actions target only the selected process, not its descendants.
- Click any column heading to sort: application name, CPU, resident memory, disk read/write rate or PID. Dense single-line rows show icons, counts beside application names, and a sortable User column. The top of the CPU list stays at the top after sampling warms up; GTK scroll anchoring no longer strands it among idle processes. Search names, PIDs, users and command lines. **Only my tasks** hides other users' processes; the default shows every readable process.
- Select a task to see its command, executable, member PIDs, threads and core-equivalent CPU use. Selection follows task identity as the list reorders, not the row position.
- **Press and hold** the target icon beside Refresh, **drag onto an app or popup**, then **release**. SyObs selects the owning task at the release position. Neither hovering nor pressing the icon alone selects anything. The release may remain with SyObs because Wayland holds the pointer grab during a drag; SyObs never sends a synthetic click to the target app. Release within 20 seconds or the watcher cancels automatically.
- **End task…** confirms before sending SIGTERM. **Force stop…** confirms before SIGKILL; this may lose unsaved work. Applications/services can restart themselves. The UI reports signals sent, not a guaranteed clean shutdown.

CPU percentages use Windows-style whole-machine capacity: **100% = all logical CPUs combined**. A process using one full core on a 16-thread machine displays about 6.25%; details show 100% of one core. RSS includes shared pages, so grouped RSS is not necessarily exclusive physical memory. Disk rates count actual storage I/O, not cached reads. `—` means unavailable; `≥` marks a lower-bound group total with some unavailable/new members. Existing swap allocation alone does not prove active swapping.

### Safe task termination

Only processes owned by your current user can be stopped; PID 1 and SyObs itself are protected. Ordinary system/root-owned tasks remain visible but read-only. **Recognized Docker-managed VMs are the exception:** their buttons use the VM manager, not root process signals (see below). No privilege escalation occurs. Ending desktop/session processes can log you out.

Confirmation captures the selected process identities. SyObs opens Linux pidfds and rechecks start times/ownership before sending any signals. PID reuse is rejected, and there is no unsafe PID-only fallback. Group actions target the listed members, not future children. No task is ever stopped automatically.

### Graphics page

Separate utilization and VRAM graphs for every detected GPU. NVIDIA uses `nvidia-smi`; AMD uses the driver's read-only sysfs counters. Temperature, power, fan percentage and shared/GTT memory appear when supported. Counters are sampled at most once every two seconds. Missing readings remain unavailable, not zero. Integrated GPU VRAM is reserved memory; shared/GTT usage is listed separately.

Graph lines remain **device-level** readings. Hover samples for best-effort historical application contributors: DRM fdinfo engine-time deltas (including AMD) and NVIDIA `pmon` SM counters where supported. Per-application VRAM owners are shown separately and never treated as evidence of execution load. Other drivers (including Intel without a supported busy counter) may show unavailable usage. Software rendering such as SwiftShader consumes CPU and will not necessarily register as hardware GPU usage.

### Virtual machines page

Detects running QEMU processes and associates Docker-backed VMs with their container IDs. Includes Omarchy's Windows VM. Each card shows host memory/CPU, container name, image and status. Selecting a managed VM in Tasks also changes its task buttons into VM controls.

- **Shut down VM…** confirms before calling `docker stop --time=120` on that exact container ID. This invokes the container's shutdown handler; Docker **forcibly terminates it after two minutes** if it has not exited. Save guest work first.
- **Force stop VM…** requires typing the container name, then uses Docker SIGKILL. This is equivalent to cutting VM power: unsaved work can be lost and guest filesystems may be damaged.
- Neither operation removes the container, virtual disks or volumes. The container's start timestamp is rechecked before an action; a detected restart requires new confirmation. No VM is stopped automatically or merely by closing its viewer.

Requires your existing Docker daemon permissions. SyObs does not grant Docker access, execute arbitrary commands as root, or request sudo/pkexec. Unsupported/non-Docker VMs show an explanation and must be controlled through their original manager. Manager discovery refreshes every five seconds.

### System page

The graphs show CPU utilization, memory/swap use, download/upload rates, physical-disk read/write rates, hottest sensor temperature, and 1/5/15-minute system load. Colored legends identify each series. Per-core utilization, individual temperatures, swap totals and uptime appear below the graphs.

Choose **1/2/5-second sampling** and **2/5/10-minute graph history**. Use **Pause / Resume** or **Clear history** without closing the window. Rates use actual elapsed time; missing sensors show “No sensors” rather than a fake zero. The first CPU and throughput samples require a second reading. History fills from the right as samples arrive.

**Hover a graph sample** to see its recorded local timestamp, reading and up to five application contributors. A vertical guide identifies the selected sample. CPU uses the same grouped interval counters as the task table; memory shows RSS owners; storage shows process read/write rates. Network attribution is unavailable without additional tracing. Temperature/load show concurrent CPU contributors explicitly as correlation, not a proven cause.

Names and values are frozen with the sample, so an exited task or reused PID does not rewrite an old peak. Hovering never polls `/proc` or invokes GPU commands. Metadata is bounded with the graph history, cleared by Clear history, never saved to disk, and only available for samples collected by this version.

GPU process/device probes are not atomic; tooltips describe their interval and limitations. DRM engines can overlap, shared clients are counted once, and inaccessible/short-lived processes are missing. A long pause resets DRM rate baselines. On the local RTX 2060, graphics-process utilization currently returns unavailable even though VRAM ownership is readable; this is shown honestly rather than inferred from memory.

## Navigation, freshness and reliability

- **Ctrl+1…4** switches Tasks / System / Graphics / Virtual machines.
- **Ctrl+F** focuses search, **Ctrl+P** pauses/resumes, and **F5** refreshes once (including while paused).
- **F9** opens End task confirmation on the Tasks page; from another page it first returns to Tasks. **F1** opens help and telemetry definitions.
- Stop controls remain in a persistent action bar. No keyboard shortcut bypasses confirmation.
- Task/system sampling, GPU queries and VM discovery have separate polling lanes, with at most one read in flight per lane. A slow `nvidia-smi` or Docker query does not hold up the task list.
- The footer shows last successful lane updates and errors. Stale task data disables task actions; stale VM discovery disables managed-VM actions. Refresh to re-enable them. PID/container identity checks still run at execution.
- Closing during an active stop operation requires confirmation and does not pretend to cancel signals or shutdown requests already sent.
- Cairo rendering is the default to avoid allocating another GPU rendering context. Set `GSK_RENDERER` explicitly before launch to override it. GPU monitoring itself can still wake a discrete GPU.

This is locally tested operator software, **not certified safety-critical or high-availability software**. Tests cover selection identity, confirmation cancellation, PID reuse, stale data, blocked probes, bounded polling, and pause/refresh/shutdown behavior. Local soak and resource measurements do not establish production uptime guarantees.

## Changelog

- **0.9.0:** Add a bulk tree toggle, double-click branch actions, and a grouped task menu with **View details**.
- **0.8.0:** Add per-branch expand/collapse controls, preserving the normal tree state when searching.
- **0.7.0:** Open the Dashboard and Tasks table as a fully expanded parent/child process tree. Keep grouped and flat modes available.

## Storage and privacy

Storage: History remains in memory only (up to 1,200 samples per graph); process telemetry retains current/previous snapshots. Command lines may contain secrets, so be careful when sharing screenshots or copying task details.
Persistent plugin data, when used, lives under `$XDG_DATA_HOME/syobs/` (default `~/.local/share/syobs/`). These plugins do not upload user data. Screenshots, clipboard text, and session names may contain private information.
GTK application IDs prevent duplicate windows. Close the application to stop timers/monitoring; disabling the bar plugin does not close an already-running application.

## Limitations

Per-process network rates, universal GPU attribution, persistent history, arbitrary privileged process termination, non-Docker VM management and automatic remediation are not included. GPU power/temperature availability depends on the driver. Not every process exposes command lines or disk counters; short-lived processes may exit between samples. Application groups are executable-based process trees rather than exact desktop-window groups. Drag targeting needs a free unmodified left-mouse binding while armed and the window owner's PID in a current process sample; some sandboxed, remote, or already-exited windows cannot be matched. Hyprland does not list native Wayland popups as separate clients: if a popup extends beyond its parent, SyObs can only infer the focused parent, and reports failure rather than guessing if it cannot identify one. SyObs refuses to override an existing plain left-mouse binding. A detached watchdog removes SyObs's temporary binding after 23 seconds even if the app crashes. Temperature availability depends on readable thermal/hwmon sensors. Network totals exclude loopback but include virtual interfaces, which can overlap physical traffic. Disk rates include physical block devices only, not loop, device-mapper, RAID, or zram devices. Memory “used” excludes MemAvailable. Load averages are runnable/waiting tasks, not percentages.

## Remove

Close the application, then run `./uninstall.sh`. It removes only the unchanged SyObs window-rule block from your Hyprland config, backing up the file first. If you edited the block, it leaves it untouched. Data is retained. Remove the plugin's data directory separately if desired.

## Development

```bash
python3 -m unittest discover -s tests -v
omarchy plugin validate .
```

`ui.py` is an independently vendored GTK helper; no sibling plugin imports are required. Commands use argument lists, not shell interpolation.
