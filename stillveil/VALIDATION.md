# Validation and release status

Stillveil 0.1.0 is a source-only development candidate. It has **not** been
installed, enabled, or applied. No lock/unlock command was executed.

## Completed without touching the running lock service

- Reviewed reference commit `7f8a7dbf1eb335cd5907163f5d47266813a1090e`.
- Confirmed bundled Service.qml is byte-identical to this host's native service
  (SHA-256 recorded in provenance.json).
- `omarchy plugin validate` passed.
- Read-only `check.py` confirmed native snapshot compatibility and existence of
  the password PAM configuration. It did not test any credentials.
- Qt 6 qmlformat parsed all four QML files.
- 5 Python contract/integrity tests passed.
- 10 Qt Quick UI tests passed (12 including test setup/cleanup), offscreen with
  the software renderer. Covered disabled preview input, masking, first typed
  character, a single Enter submission, busy/empty guards, clearing entry,
  small-screen containment and escaped image paths.
- An ordinary Preview.qml instance ran offscreen for three seconds without
  diagnostic output and was terminated. No window appeared on the desktop.

The tests caught and corrected an Enter-event propagation issue (which could
emit two submissions) and stale child focus after hiding the password prompt.

## Explicitly not validated

- Actual WlSessionLock ownership, unlocking, failed PAM checks or fingerprint.
- Multiple monitors, hotplug, compositor/shell crashes, suspend/resume, orphaned
  lock recovery, native display blanking, or alternative PAM stacks.
- GPU-rendered blur/avatar masking quality on hardware or real accessibility
  tooling. Headless software-renderer tests do not qualify shader effects.
- Future Omarchy versions with a different service or view contract.

Before enabling on a primary machine, test in a disposable/nested session with
an independent recovery path. Test valid/invalid/empty passwords, repeated
attempts, keyboard layouts, fingerprint success/failure, lock on all outputs,
output disconnect/reconnect, suspend/resume and shell/compositor failure. Verify
that no desktop input can reach applications while locked. A native service
snapshot reduces new authentication code; it is not proof of security.

No Installr release inventory, activation script, package installation, shell
rescan/restart, PAM modification or user configuration changes were made.
