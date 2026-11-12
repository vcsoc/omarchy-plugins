# Installr

A GTK4 installer and backup manager for signed VCSoc Omarchy plugins.

## Portable AppImage

An x86_64 AppImage is built under `installr/dist/Installr-0.1.0-x86_64.AppImage`. It bundles GTK, Python, OpenSSL, and all 13 signed plugin releases. Target: X11/Wayland GNU/Linux with glibc 2.35+; Omarchy is still required for plugin installation/removal. See [AppImage instructions](packaging/README.md) for usage, FUSE-free execution, checksums/signatures, and rebuilding.

## Start

```bash
python3 installr/app.py
```

Or install the application launcher:

```bash
./installr/install.sh
```

Requirements: Python 3.11+, `python-gobject`, `gtk4`, `openssl`, Omarchy with third-party plugin support. Individual plugins may need additional packages. Installr does **not** silently install system dependencies, supply sudo passwords, or bypass privilege prompts. Install interactive/device-setup plugins from a terminal if their scripts require interaction.

## Discovery

The library path is editable. Installr recursively scans that folder's subfolders for **`installr.json`**, and independently scans `$XDG_CONFIG_HOME/omarchy/plugins/` (normally `~/.config/omarchy/plugins/`). In this repository the default library is the parent of `installr/`, so all sibling plugin projects are found. A distribution can also place plugins inside `installr/plugins/`; scanning the parent finds them there too.

Every one of the 13 plugin projects has an `installr.json` marker and an Ed25519 detached signature, `installr.json.sig`. The marker contains:

- Plugin ID, release version, and publisher ID
- SHA-256 hashes of release files
- Install/uninstall script names (or native Omarchy fallback)
- Explicit configuration/data paths for backup

The marker and its signature must travel together with the release files. Old installed copies without these files are shown as **unsigned installed copies**, not falsely claimed to be signed. Installr matches their IDs to trusted source projects for backup/removal. Reinstalling through Installr deploys the signature and verifies the installed release.

## Use

1. Select the library folder and click **Scan**.
2. Click an app's **install** pill to install that app alone, or select individual releases / **Select all** for bulk actions. Click an **installed** pill to reveal a **slide-to-uninstall** control. Drag its handle all the way right to confirm; a partial drag resets, and × cancels. Installr backs up before removal and stops if backup fails. Close the app first. Install/uninstall controls are disabled without the required verified release.
3. Choose **Install selected**, **Uninstall selected**, or **Backup selected**.
4. Review the confirmation and operation results. Individual failures do not stop the remaining selected projects.

Installing skips existing installations. To update, back up and uninstall first, then install the new signed source. Close plugin application windows before uninstalling. Uninstalling through the GUI makes a backup first; if backup fails, that removal is not attempted. The standalone CLI is explicit and does not implicitly back up before `uninstall`.

Installr executes scripts only from a newly staged, verified copy containing signed files. Unknown publishers, invalid signatures, changed release files, unsigned scripts, traversal paths, and symlinked release files are rejected. A signed release's scripts still run with your user permissions: signatures establish provenance, **not** sandboxing or a security audit. Network-fetched dependencies (such as Godseye's npm dependencies) are not authenticated by Installr's signature; their own lockfile/integrity mechanism applies.

## Configuration backups

Archives live under `$XDG_DATA_HOME/installr/backups/`. They are mode **0600**, unencrypted `.tar.gz` archives. Backups contain the plugin's declared configuration/data paths, its bar/plugin entries from Omarchy's shell settings, and a `backup.json` report of missing paths and skipped symlinks. There is no automatic restore: inspect archives and restore files manually with applications closed.

**Backups may contain credentials, clipboard text, screenshots, and other private data.** Godseye's local `.env` is included when present. Paneweave's backup includes the shared Hyprland `bindings.lua`; Logitech Easy-Switch includes shared Solaar rules. Do not blindly overwrite these shared files when restoring. Signing keys are never part of plugin backups.

Configuration coverage is declarative, not magical discovery of arbitrary application state. Review each plugin's `installr.json` to see its exact scope. No plugin currently declares system-wide `/etc` configuration. Runtime caches, downloaded dependencies, and unrelated shell configuration are excluded.

## Signing and trust

Installr trusts only its bundled `vcsoc-public.pem`; it never trusts a key supplied by a discovered plugin. Obtain Installr itself from a source you trust and compare this public-key file's SHA-256 fingerprint through an independent channel:

```text
94c8d165a940c86f123ddce014dcb2a6e868c9ec97ccc30d1fcff2e9cea5eb6d
```

This is a locally generated VCSoc publishing identity, **not** a certificate-authority-verified identity or an Omarchy endorsement. There is no revocation service or anti-downgrade protection in this version.

The private key was created outside the repository at:

```text
~/.local/share/installr/keys/vcsoc-ed25519.pem
```

It is owner-readable only. Never commit, distribute, or include it in a plugin archive. Back it up securely/encrypted yourself. Anyone with this key can sign trusted releases. Loss of the key requires distributing a new trust anchor; key replacement is deliberately not automatic.

After changing any signed release file, its signature becomes invalid until you publish again:

```bash
python3 installr/release.py sign \
  --key "$HOME/.local/share/installr/keys/vcsoc-ed25519.pem" \
  deskdrop syobs paneweave
```

For a **new, separate publishing installation only**, `release.py init-key --key /private/location/key.pem` creates a key and public anchor, refusing to overwrite existing ones. Do not run it to update ordinary plugin releases.

The release signing inventory excludes tests, caches, `.git`, `node_modules`, virtual environments, `.env`, logs, and backup files. Secrets must never be added to source release files. Test source is not deployed as executable plugin content.

## CLI and testing

```bash
python3 installr/core.py scan .
python3 installr/core.py verify ./deskdrop
python3 installr/core.py backup ./paneweave
python3 installr/core.py install ./syobs
python3 installr/core.py uninstall ./syobs
python3 -m unittest discover -s installr/tests -v
```

CLI `install` and `uninstall` execute immediately; the GUI adds confirmation. Installed code that has been locally modified can still be backed up if its original metadata signature is valid, but cannot supply executable uninstall scripts: use a trusted source release instead.

## Remove Installr

Close Installr and run `./installr/uninstall.sh`. This removes only its launcher/application, retaining plugin installations, backups, preferences, and private signing keys.
