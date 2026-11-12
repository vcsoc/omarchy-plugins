# Paneweave 1.2.1 validation

## Cursor-preserving rotation

Rotate Apps now suppresses automatic cursor warps within a single synchronous
Lua batch and restores the previous `cursor.no_warps` value afterward, including
on dispatcher errors. No persistent Hyprland configuration is changed.

34 unit tests passed, including execution of the Lua guard against success,
returned-error and thrown-error stubs with both initial preference values.
Live checks on three disposable windows passed 27 rotations across Dwindle,
Free and Scrolling modes: cursor coordinates and warp preference were unchanged,
and workspace focus remained unchanged. No user application was rotated.

## Earlier mode validation (1.2.0)

Hyprland 0.56.2, commit efb50993780079460b0cbed1363e2166a2de1d9f.

Confirmed root cause against the matching Hyprland source and a disposable
window: `Internal::parseToggleStr` accepts `enable`/`on`, `disable`/`off`,
and `toggle`. Unknown values, including Paneweave's former `set`/`unset`,
fall back to toggle. This affected workspace mode and single-window operations.

The former mode indicator also called all nonfloating windows Dwindle, even
when `hyprctl workspaces` reported `tiledLayout: scrolling`. Dwindle now
selects its native layout explicitly and verifies the resulting state before
reporting success. Scrolling has its own explicit button and app navigation.

Local checks:
- 32 unit tests passed, including repeated selection, real-layout status,
  rejected compositor changes, scope, geometry, and rotation regressions.
- Live compositor check used three disposable Foot windows on workspace 99,
  temporary Paneweave state, and a temporary matching window rule. Reproduced
  the old action's toggle behavior, then tested Dwindle three times, Free twice,
  Scrolling twice, and Dwindle twice. Every corrected selection matched the
  compositor's floating flags and native layout; workspace focus was unchanged.
  Test windows were terminated and temporary rules disabled afterward.
- QML syntax parsed with Qt 6 qmlformat. Screenshot/OCR of the installed
  panel confirmed the Dwindle, Scrolling, and Free controls. The panel is wider,
  its mode section follows its content height, and short screens can scroll
  rather than leaving controls outside the panel.

An existing scope test initially lacked isolation for a newly introduced IPC
path. It briefly selected Dwindle on workspace 3; Scrolling was restored.
That test now mocks compositor evaluation. Mode tests prohibit live subprocess
calls and simulate the installed compositor's toggle fallback explicitly.

These checks are not exhaustive UI automation or multi-monitor hardware
qualification. Other compositor versions need their own API validation.
