# Build on an older glibc baseline, not the developer's rolling-release host.
FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-gi gir1.2-gtk-4.0 openssl ca-certificates \
    binutils patchelf squashfs-tools file desktop-file-utils fonts-dejavu-core adwaita-icon-theme \
    && rm -rf /var/lib/apt/lists/*
COPY assemble.sh /assemble.sh
ENTRYPOINT ["bash", "/assemble.sh"]
