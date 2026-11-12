# Installr AppImage

## Run the built application

```bash
chmod +x installr/dist/Installr-0.1.0-x86_64.AppImage
./installr/dist/Installr-0.1.0-x86_64.AppImage
```

If FUSE is missing or disabled:

```bash
./installr/dist/Installr-0.1.0-x86_64.AppImage --appimage-extract-and-run
```

The image contains Python 3.10, GTK4, PyGObject, OpenSSL, fonts/icons, the trusted public key, and all 13 signed plugin source releases. It contains **no private signing key**, user configuration, credentials, or plugin dependencies downloaded at installation time. Plugin sources inside the image are read-only; Installr stages verified copies into temporary directories before execution.

Default discovery uses the bundled library. You can instead select a local folder, including newer signed releases. Installed plugins are scanned separately as before.

## Compatibility

- **Architecture:** x86_64/AMD64; not ARM64.
- **Baseline:** GNU/Linux with glibc **2.35 or newer**, built in Ubuntu 22.04.
- **Desktop:** an X11 or Wayland graphical session.
- Normal execution requires FUSE; extract-and-run does not.
- Alpine/musl systems, older glibc distributions, and systems whose security policy prohibits AppImages are not supported by this build.
- Portable GUI, verification, and backups do not require host Python or GTK packages.
- **Installing/removing Omarchy plugins still requires Omarchy and omarchy-shell.** Individual plugins also retain their own host dependencies (GTK/Python, mpv, tesseract, PipeWire, etc.). This image does not turn Omarchy plugins into universal desktop applications.

The bundle uses Cairo rendering to avoid coupling its simple UI to a particular GPU driver. Host commands run with the original host library/Python environment, not the AppImage's bundled libraries.

AppImage is appropriate for a downloadable installer with direct host configuration access. Flatpak provides a more standardized runtime and better sandboxing, but managing host plugins and executing host installers would require broad permissions and a host bridge. Neither format guarantees every Linux distribution.

## Verify the download

Compare the public-key fingerprint against a trusted, independent copy of Installr's documentation before trusting a public key downloaded alongside a release.

```bash
cd installr/dist
sha256sum -c Installr-0.1.0-x86_64.AppImage.sha256
openssl pkeyutl -verify -pubin -inkey vcsoc-public.pem -rawin \
  -in Installr-0.1.0-x86_64.AppImage \
  -sigfile Installr-0.1.0-x86_64.AppImage.sig
```

The `.sig` is produced only when the build is invoked with `--sign-key`. A checksum detects corruption but does not authenticate a publisher by itself.

## Build

On an x86_64 host with Docker access, OpenSSL, and Python:

```bash
python3 installr/build-appimage.py
# Optional release signing, done on the host AFTER Docker exits:
python3 installr/build-appimage.py \
  --sign-key "$HOME/.local/share/installr/keys/vcsoc-ed25519.pem"
```

Docker installs baseline dependencies in a builder image; it does not install packages on the host. Only a staged public application/plugin context is mounted read-only, plus the writable `dist/` output directory. No home directory or private key is mounted into the container. The publisher's private key is used only by host OpenSSL for the final artifact signature.

AppImage tooling is downloaded from official AppImage GitHub releases and checked against pinned SHA-256 hashes in `build-appimage.py`. Continuous upstream URLs can change: the build then fails instead of silently accepting a different binary. Update pins only after reviewing the new release. Ubuntu package versions may advance to include security fixes; the build records the versions in `dist/build-packages.txt`. This is a scripted build, not a claim of byte-for-byte reproducibility.

Output files:

- `Installr-0.1.0-x86_64.AppImage`
- SHA-256 checksum and optional detached Ed25519 signature
- Trusted public key
- Ubuntu package inventory and AppImage tool hashes
- Bundled plugin verification report

## Checks

```bash
./installr/dist/Installr-0.1.0-x86_64.AppImage --self-test
./installr/dist/Installr-0.1.0-x86_64.AppImage --appimage-extract-and-run --self-test
./installr/dist/Installr-0.1.0-x86_64.AppImage --cli scan
python3 -m unittest discover -s installr/tests -v
```

`--self-test` builds the complete GTK interface without presenting a window, verifies all 13 bundled releases, and stores preferences only in a temporary directory. It requires a graphical session. CLI scan is read-only and also works without a display. CLI install/uninstall execute immediately without the GUI's confirmation, as documented in the main README.
