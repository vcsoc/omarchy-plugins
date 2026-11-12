#!/usr/bin/env bash
set -euo pipefail
# /input is a read-only, verified build context without any publishing keys.
# /output is the only writable host mount.
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
app="$work/Installr.AppDir"
mkdir -p "$app/usr/bin" "$app/usr/lib" "$app/usr/share/installr" "$app/etc/fonts"
cp /usr/bin/python3.10 "$app/usr/bin/python3"
cp /usr/bin/openssl "$app/usr/bin/"
cp -a /usr/lib/python3.10 "$app/usr/lib/"
mkdir -p "$app/usr/lib/python3/dist-packages"
cp -a /usr/lib/python3/dist-packages/gi "$app/usr/lib/python3/dist-packages/"
# Bundle GTK/Python dependencies but use the host loader and glibc.
for library in /usr/lib/x86_64-linux-gnu/*.so*; do
  case "$(basename "$library")" in
    ld-linux*|libc.so*|libm.so*|libdl.so*|libpthread.so*|librt.so*|libresolv.so*|libnss_*|libutil.so*|libanl.so*|libBrokenLocale.so*) continue ;;
  esac
  cp -L "$library" "$app/usr/lib/"
done
cp -a /usr/lib/x86_64-linux-gnu/girepository-1.0 "$app/usr/lib/"
mkdir -p "$app/usr/lib/gio"
if [[ -d /usr/lib/x86_64-linux-gnu/gio/modules ]]; then cp -a /usr/lib/x86_64-linux-gnu/gio/modules "$app/usr/lib/gio/"; fi
cp -a /usr/lib/x86_64-linux-gnu/gdk-pixbuf-2.0 "$app/usr/lib/"
cp /usr/lib/x86_64-linux-gnu/gdk-pixbuf-2.0/gdk-pixbuf-query-loaders "$app/usr/bin/"
cp -a /usr/share/glib-2.0 /usr/share/icons /usr/share/fonts /usr/share/doc "$app/usr/share/"
cat > "$app/etc/fonts/fonts.conf" <<'EOF'
<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig><dir prefix="relative">../../usr/share/fonts</dir><dir>/usr/share/fonts</dir><dir prefix="xdg">fonts</dir><cachedir prefix="xdg">fontconfig</cachedir></fontconfig>
EOF
cp -a /input/application/. "$app/usr/share/installr/"
cp /input/packaging/THIRD-PARTY.md "$app/usr/share/installr/"
mkdir -p "$app/usr/share/installr/packaging"
cp /input/packaging/README.md "$app/usr/share/installr/packaging/README.md"
dpkg-query -W > "$app/usr/share/installr/build-packages.txt"
cp /input/packaging/AppRun "$app/AppRun"
chmod +x "$app/AppRun"
cp /input/packaging/installr.desktop "$app/"
cp /input/packaging/installr.svg "$app/"
cp /input/packaging/installr.svg "$app/.DirIcon"
find "$app" -type d -name __pycache__ -prune -exec rm -rf {} +
# Test verification with the bundled baseline Python before packaging.
"$app/AppRun" --cli scan "$app/usr/share/installr/plugins" > /output/bundled-verification.json
cp /input/tools/appimagetool.AppImage "$work/appimagetool"
chmod +x "$work/appimagetool"
(cd "$work" && ./appimagetool --appimage-extract >/dev/null)
ARCH=x86_64 VERSION=0.1.0 "$work/squashfs-root/AppRun" --runtime-file /input/tools/runtime-x86_64 "$app" "$work/Installr-0.1.0-x86_64.AppImage"
# Publish with rename so an already-running AppImage can retain its old inode.
published=$(mktemp /output/.Installr-XXXXXX.AppImage)
cp "$work/Installr-0.1.0-x86_64.AppImage" "$published"
chmod 755 "$published"
mv -f "$published" /output/Installr-0.1.0-x86_64.AppImage
sha256sum /output/Installr-0.1.0-x86_64.AppImage > /output/Installr-0.1.0-x86_64.AppImage.sha256
# Record the actual build packages; rebuilding later can pick up security fixes.
dpkg-query -W > /output/build-packages.txt
