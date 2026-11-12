# Lockscreen

A minimal Omarchy lock-screen plugin that retains Omarchy's native secure
session-lock and PAM authentication flow while replacing its visual interface.

![Lockscreen preview](preview.png)

## Features

- Native `WlSessionLock` lifecycle.
- Native Omarchy password and fingerprint PAM authentication.
- Current wallpaper with a dark blur, time, date, and a centered avatar,
  username, and immediately available password field.
- Full-screen "Going to sleep..." and "Shutting down..." status on logind
  power-preparation events, including lid-close sleep. Resume restores the
  password field without unlocking the session.
- Avatar fallback order: AccountsService, `~/.face`, `~/.face.icon`, then a
  built-in icon.
- The standard `Super+Ctrl+L` shortcut through the `omarchy.lock` clone
  mechanism.
- Optional display blank-delay setting (the active output is deliberately not
  powered off while locked).

## Install

From this repository's root:

```sh
omarchy plugin add ./lockscreen --enable
```

Or install from a Git repository containing this plugin directory. Disable it
to restore the built-in lock service:

```sh
omarchy plugin disable lockscreen
```

## Avatar

The simplest per-user avatar setup is:

```sh
cp your-avatar.png ~/.face
```

## Optional blank delay

Create `~/.config/omarchy/lock-screen.json`:

```json
{
  "blankDelaySeconds": 30
}
```

The default is five seconds. Values are constrained to 0–86400 seconds. For
output safety, expiry records an event but does not switch off the active
monitor.

## Power transitions

The plugin listens to `org.freedesktop.login1` using `dbus-monitor` (required
on `PATH`). Sleep uses the existing secure session lock and Omarchy's existing
sleep inhibitor; this plugin does not add a power delay or initiate power actions.
Shutdown uses a non-interactive overlay when the session is not already locked.
Status is best-effort while the compositor is alive: it cannot remain visible
once the display turns off or the graphical session exits. Shutdown preparation
also covers reboot, for which logind emits the same signal.

## Security design

- Locking is refused unless Omarchy's password PAM profile is available.
- Passwords are passed only to `PamContext`; they are never logged or sent to
  an external process, and the visible input copy is cleared on submission.
- External commands use argument arrays rather than a shell, so runtime values
  cannot become shell code.
- No network access, privilege escalation, power actions, screenshots, or
  configuration writes are performed.
- Fingerprint authentication is enabled only when both its PAM profile and an
  enrolled fingerprint are present.
- The lock surface never turns off the only output, avoiding placeholder-output
  failures that can strand a Wayland session lock.

As with any lock-screen component, test it from a disposable session before
relying on it. See [runtime troubleshooting](docs/runtime-troubleshooting.md).

## Validate

```sh
omarchy plugin validate ./lockscreen
node --test lockscreen/tests/*.test.cjs
```

## Origin and license

Based on
[`iamcheyan/omarchy-lock-screen`](https://github.com/iamcheyan/omarchy-lock-screen),
with its identity changed to `lockscreen` and additional hardening. Released
under the MIT License; see [LICENSE](LICENSE).
