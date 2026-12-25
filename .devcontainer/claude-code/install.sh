#!/usr/bin/env bash
# Installs a pinned Claude Code native binary into the image (runs as root at build).
# The official feature (ghcr.io/anthropics/devcontainer-features/claude-code) has no
# version option, and the native installer (claude.ai/install.sh) installs into $HOME
# and auto-updates, so neither pins. This downloads the release binary directly and
# refuses it unless its sha256 matches the one recorded here.
#
# Bumping: set VERSION, then take the linux checksums from
# https://downloads.claude.ai/claude-code-releases/$VERSION/manifest.json after
# verifying manifest.json.sig (see https://code.claude.com/docs/en/setup, "Binary
# integrity and code signing"). The 2.1.352 values below were copied from a manifest
# whose signature verified against key 31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE.
set -euo pipefail

# >= 2.1.281: earlier releases leave AGENTS.md, this project's only agent guide, out of the
# first session in a new container.
VERSION=2.1.352
SHA256_X64=8bc94a846d365351c589c3e249b3c15de0f4fa7b17e32b903ad137d9cfdfa2fa
SHA256_ARM64=c8cb45c2b0d99c8ff8c8d5c82bee3164a367da500de74635afb656278edf8588

case "$(uname -m)" in
    x86_64) platform=linux-x64 sha256=$SHA256_X64 ;;
    aarch64 | arm64) platform=linux-arm64 sha256=$SHA256_ARM64 ;;
    *)
        echo "claude-code feature: unsupported architecture $(uname -m)" >&2
        exit 1
        ;;
esac

tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
curl --proto '=https' --proto-redir '=https' --tlsv1.2 -fsSL -o "$tmp" "https://downloads.claude.ai/claude-code-releases/$VERSION/$platform/claude"
echo "$sha256  $tmp" | sha256sum -c -
install -m 0755 "$tmp" /usr/local/bin/claude
/usr/local/bin/claude --version
