# Reference review

Repository: https://github.com/iamcheyan/omarchy-lock-screen.git
Reviewed commit: `7f8a7dbf1eb335cd5907163f5d47266813a1090e`.
Inspected manifest, README, refactor plan, License, Service.qml and LockView.qml.
The reference checkout lives in a temporary directory; it was not installed.

## What it implements

- A `service` plugin replacing `omarchy.lock` through `omarchy.clonedFrom`.
- A service based on Omarchy's native WlSessionLock/PAM implementation.
- A mostly presentation-only LockView with a blurred wallpaper, upper clock and
  date, lower avatar/username, and click/Space-to-reveal password entry.
- Local avatar lookup and fallback; no bundled external image downloads.

This separation is the right direction: an attractive overlay alone is not a
secure screen lock. Security comes from compositor session-lock ownership and
native authentication, not the password box's appearance.

## Findings and cautions

1. **Documentation and code diverge on display blanking.** The README describes
   native blanking and a configurable default five-second delay. In the reviewed
   code `runBlank()` only logs `blank-skipped: keep-output-alive`. The timer can
   fire, but it does not blank the display. Its refactor plan explains a
   machine-specific single-output/placeholder-screen crash concern. This is not
   a universal fix and should not silently replace this host's power behavior.
2. **The native service is not unchanged.** Compared with this host's service,
   there are blank-delay/config parsing additions, a no-op blank function, and
   differences in stranded-lock reset/IPC logic. Claims of an untouched native
   lifecycle are therefore too broad for this revision.
3. **README translations disagree.** Some paragraphs describe network/battery
   status, screenshots and power controls that the current view does not have.
4. **The declared delay accepts zero and very large values without a practical
   upper bound.** It does not define a clear disabled-timer semantic. Stillveil
   avoids this extra configuration surface entirely.
5. **Input and recovery need real testing.** A visual preview cannot establish
   multi-monitor lock ownership, PAM success/failure, fingerprint behavior,
   suspend/resume or recovery after a shell crash.

## Stillveil decisions

- Implement our own Qt Quick face and native-contract adapter from scratch.
- Preserve this host's actual native service byte-for-byte, with provenance and
  its license, rather than copying the reference's modified security service.
- Keep authentication outside the visual component; no unlock command/signal in
  the face, no independent authentication backend, no shell command buttons.
- Retain the first typed character, suppress duplicate submissions while busy,
  clear on Escape/disable, mask immediately, and escape local image URL paths.
- Provide a separate **windowed, input-disabled** preview using synthetic data.
  Never launch Service.qml to test appearance.
- Do not install, enable, replace the current service, invoke locking, change
  power settings, or publish this candidate as a qualified signed release.

## Limits of this review

This is a code/integration review, not an audit proving either project secure.
Native PAM service presence alone does not prove the system's PAM stack is
correct or that authentication will succeed. Native snapshot reuse also means
native bugs and future compatibility changes remain relevant.
