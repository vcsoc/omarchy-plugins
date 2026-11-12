# Bundled runtime notices

Installr and its helper UI are distributed under the included MIT license. The separately signed plugin source projects each carry their own LICENSE files.

This AppImage also bundles Ubuntu 22.04 packages including Python, PyGObject, GTK4, GLib, OpenSSL, Cairo, Pango, Fontconfig, fonts, icons, and their supporting libraries. They retain their own licenses, including LGPL, Python, Apache, MIT-style, and font licenses. Their copyright/license notices are included under `usr/share/doc/` inside the AppImage. The exact package versions used to build the image are distributed in `build-packages.txt`.

Corresponding Ubuntu source packages and upstream source information are available through the Ubuntu archive and Launchpad:

- https://archive.ubuntu.com/ubuntu/
- https://launchpad.net/ubuntu/jammy

For a given bundled package/version, enable the matching Jammy `deb-src` repositories (including updates/security), then use `apt-get source <source-package>=<version>`. `apt-cache showsrc` and the package copyright file identify upstream sources. The AppImage build recipe is in Installr's `packaging/` folder.

To inspect or substitute bundled libraries for debugging/modification, run:

```bash
./Installr-0.1.0-x86_64.AppImage --appimage-extract
./squashfs-root/AppRun
```

The AppImage packaging tools/runtime come from the AppImage project:

- https://github.com/AppImage/appimagetool
- https://github.com/AppImage/type2-runtime

The build records their download URLs and checksums in `build-tools.json`. The signature authenticates the published image; it does not prohibit extracting or modifying your own copy.
