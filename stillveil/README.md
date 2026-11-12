# Stillveil

An independent Omarchy lock-screen **interface replacement**, created in this
folder. **Not installed, enabled, or applied.** Version 0.1.0 is a development
candidate, not a security-qualified release.

## Design

Inspired by [iamcheyan/omarchy-lock-screen](https://github.com/iamcheyan/omarchy-lock-screen):
softly blurred current wallpaper, a large clock/date near the top, and a circular
avatar, username and compact password field near the bottom. Stillveil's visual
implementation is newly written, not a renamed copy of the reference QML.

- Click, press Space/Enter, or start typing to reveal the password field.
  The first printable character is retained. Space before revealing opens the
  field; reveal first if your password starts with a space.
- Enter or the arrow submits; Escape clears and hides the entry, **not unlocks**.
- Passwords stay masked, with no last-character reveal or predictive input.
- Busy and failure feedback; native fingerprint authentication remains available.
- Avatar fallback: AccountsService → `~/.face` → `~/.face.icon` → initial.
- Layout scales for small displays; missing images fall back to a dark background
  and an initial. No power, network, screenshot or arbitrary command buttons.

## Security boundary

**Authentication was deliberately not reinvented.** `Service.qml` is a byte-for-
byte snapshot of this machine's installed Omarchy lock service, under its MIT
license. It provides `WlSessionLock`, per-output lock surfaces, password and
fingerprint PAM, native recovery, wake/blank behavior and the existing `lock`
IPC. `LockView.qml` adapts our new `LockFace.qml` to that service's interface.

`manifest.json` declares `omarchy.clonedFrom: omarchy.lock`, so a future explicit
enable uses Omarchy's replacement mechanism rather than running two lock daemons.
No PAM, compositor, keybinding or idle configuration is modified.

Unlike the reference's current implementation, Stillveil **does not disable
native display blanking** or introduce a blank-delay setting. See `REVIEW.md`.

The service is a snapshot, **not automatically updated** with Omarchy. Run
`python3 check.py` before any future deployment. A mismatch requires reviewing
and updating the service and provenance, then retesting; never blindly override
the check. Do not edit/reload/disable any active lock plugin while locked.

## Safe visual preview (optional)

```bash
./stillveil/preview.sh
```

This opens an ordinary, closable Qt window, **not a lock screen**. It uses a
synthetic username and dark fallback background. The state selector shows Idle,
Password, Verifying and Failure. Password entry is disabled: do not enter real
credentials. Escape or the window close button exits.

The preview does not import the native service, PAM, Wayland session-lock or
shell IPC. It never replaces the active lock screen. It has not been opened on
your desktop during development; tests run offscreen instead.

## Read-only checks

```bash
python3 stillveil/check.py
omarchy plugin validate "$PWD/stillveil"
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software \
  /usr/lib/qt6/bin/qmltestrunner -input stillveil/tests -o -,txt
python3 -m unittest discover -s stillveil/tests -v
```

Requires Qt 6 Quick/Controls/Effects, Qt Test for tests, and Omarchy/Quickshell
with its existing PAM configuration for eventual real use.

## Future installation — deliberately not performed

There is no auto-installer or activation hook. After isolated security testing,
compatibility review, and a backup of `~/.config/omarchy/shell.json`:

1. While **unlocked**, copy this folder to
   `~/.config/omarchy/plugins/vcsoc.stillveil/`.
2. Rescan with `omarchy-shell shell rescanPlugins` and explicitly enable with
   `omarchy plugin enable vcsoc.stillveil`.
3. Verify the native service is replaced, rather than duplicated. The existing
   lock shortcut and `omarchy system lock` should then use Stillveil.
4. To return to the original screen, **unlock first**, then run
   `omarchy plugin disable vcsoc.stillveil`. Confirm `omarchy.lock` is restored
   before removing the disabled plugin directory.

These are future instructions, not evidence of a successful activation test.
Do not use a visual preview or passing unit tests as proof of secure locking.
This candidate is intentionally not added to Installr's signed release catalog
or bundled AppImage pending real lock/unlock and recovery validation.

## Files and licensing

- `LockFace.qml`: original presentation-only component.
- `LockView.qml`: native interface adapter and local avatar candidates.
- `Service.qml`: unchanged Omarchy authentication/session lifecycle snapshot.
- `Preview.qml`, `preview.sh`: independent non-locking demonstration.
- `check.py`, `provenance.json`: read-only native compatibility check.
- `REVIEW.md`, `VALIDATION.md`: source review and testing limitations.

Original work: MIT (`LICENSE`). Native service: `licenses/OMARCHY.txt`.
Reference acknowledgment and its license: `licenses/REFERENCE.txt`.
