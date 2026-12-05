#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TUI_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
BIN_DIR="${HOME}/.local/bin"
COMMAND_PATH="$BIN_DIR/shipglows-tui"

BUN_VERSION="1.3.14"
BUN_RELEASE_BASE="https://github.com/oven-sh/bun/releases/download/bun-v${BUN_VERSION}"
BUN_LINUX_X64_SHA256="951ee2aee855f08595aeec6225226a298d3fea83a3dcd6465c09cbccdf7e848f"
BUN_LINUX_X64_BASELINE_SHA256="a063908ae08b7852ca10939bbdc6ceed3ddabce8fb9402dce83d65d73b36e6c7"
BUN_LINUX_ARM64_SHA256="a27ffb63a8310375836e0d6f668ae17fa8d8d18b88c37c821c65331973a19a3b"
BUN_DARWIN_X64_SHA256="4183df3374623e5bab315c547cfa0974533cd457d86b73b639f7a87974cd6633"
BUN_DARWIN_ARM64_SHA256="d8b96221828ad6f97ac7ac0ab7e95872341af763001e8803e8267652c2652620"

if [ ! -f "$TUI_DIR/package.json" ]; then
  echo "ShipGlows TUI package not found at: $TUI_DIR" >&2
  exit 1
fi

mkdir -p "$BIN_DIR"

die() {
  echo "ShipGlows TUI install failed: $1" >&2
  exit 1
}

checked_download() {
  local url="$1"
  local destination="$2"
  local label="$3"

  rm -f -- "$destination"
  if ! curl \
    --fail \
    --show-error \
    --silent \
    --location \
    --proto '=https' \
    --tlsv1.2 \
    --retry 3 \
    --retry-connrefused \
    --connect-timeout 15 \
    --output "$destination" \
    "$url"; then
    rm -f -- "$destination"
    die "download failed for $label: $url"
  fi

  if [ ! -s "$destination" ]; then
    rm -f -- "$destination"
    die "empty download refused for $label: $url"
  fi
}

compute_sha256() {
  local file_path="$1"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$file_path" | awk '{print tolower($1)}'
    return 0
  fi
  if command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$file_path" | awk '{print tolower($1)}'
    return 0
  fi
  return 1
}

verify_sha256() {
  local file_path="$1"
  local expected_sha256="$2"
  local label="$3"
  local actual_sha256

  [[ "$expected_sha256" =~ ^[0-9a-f]{64}$ ]] || die "missing or invalid expected SHA-256 for $label"
  actual_sha256="$(compute_sha256 "$file_path")" || die "sha256sum or shasum is required to verify $label"
  [ "$actual_sha256" = "$expected_sha256" ] || die "checksum mismatch for $label (expected $expected_sha256, got ${actual_sha256:-unavailable})"
}

linux_supports_avx2() {
  if [ "${SHIPGLOWS_BUN_FORCE_BASELINE:-0}" = "1" ]; then
    return 1
  fi
  if [ -r /proc/cpuinfo ] && ! grep -qE '(^|[[:space:]])avx2([[:space:]]|$)' /proc/cpuinfo; then
    return 1
  fi
  return 0
}

resolve_bun_target() {
  local os_name="$1"
  local arch_name="$2"
  case "${os_name}:${arch_name}" in
    Linux:x86_64|Linux:amd64)
      if linux_supports_avx2; then
        printf '%s|%s\n' "bun-linux-x64" "$BUN_LINUX_X64_SHA256"
      else
        printf '%s|%s\n' "bun-linux-x64-baseline" "$BUN_LINUX_X64_BASELINE_SHA256"
      fi
      ;;
    Linux:aarch64|Linux:arm64)
      printf '%s|%s\n' "bun-linux-aarch64" "$BUN_LINUX_ARM64_SHA256"
      ;;
    Darwin:x86_64|Darwin:amd64)
      printf '%s|%s\n' "bun-darwin-x64" "$BUN_DARWIN_X64_SHA256"
      ;;
    Darwin:arm64|Darwin:aarch64)
      printf '%s|%s\n' "bun-darwin-aarch64" "$BUN_DARWIN_ARM64_SHA256"
      ;;
    *)
      die "unsupported platform for pinned Bun install: ${os_name}/${arch_name}"
      ;;
  esac
}

extract_bun_binary() {
  local archive_path="$1"
  local target_name="$2"
  local dest_dir="$3"
  local member_rel="${target_name}/bun"

  if command -v unzip >/dev/null 2>&1; then
    unzip -q -o "$archive_path" "$member_rel" -d "$dest_dir" >/dev/null 2>&1 || die "failed to extract $member_rel from archive"
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c '
import os, stat, sys, zipfile
archive_path, member_rel, dest_dir = sys.argv[1:4]
dest_root = os.path.realpath(dest_dir)
with zipfile.ZipFile(archive_path) as zf:
    info = zf.getinfo(member_rel)
    if stat.S_ISLNK(info.external_attr >> 16):
        sys.exit(1)
    out_path = os.path.realpath(os.path.join(dest_root, member_rel))
    if not (out_path == dest_root or out_path.startswith(dest_root + os.sep)):
        sys.exit(1)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with zf.open(info, "r") as src, open(out_path, "wb") as dst:
        dst.write(src.read())
' "$archive_path" "$member_rel" "$dest_dir" || die "failed to extract $member_rel from archive"
  else
    die "unzip or python3 is required to extract Bun"
  fi

  local extracted="$dest_dir/$member_rel"
  [ -f "$extracted" ] && [ ! -L "$extracted" ] || die "verified archive did not contain $member_rel"
}

install_pinned_bun() {
  command -v curl >/dev/null 2>&1 || die "curl is required to install Bun"

  local target_spec target_name expected_sha256
  target_spec="$(resolve_bun_target "$(uname -s)" "$(uname -m)")"
  IFS='|' read -r target_name expected_sha256 <<< "$target_spec"

  (
    umask 077
    local temporary_dir destination_candidate bun_bin_dir bun_dest
    temporary_dir="$(mktemp -d "${TMPDIR:-/tmp}/shipglows-bun.XXXXXX")"
    destination_candidate=""
    cleanup() {
      rm -rf -- "$temporary_dir"
      if [ -n "$destination_candidate" ]; then
        rm -f -- "$destination_candidate"
      fi
    }
    trap cleanup EXIT HUP INT TERM

    local archive_name="${target_name}.zip"
    local archive_path="$temporary_dir/$archive_name"
    local extract_dir="$temporary_dir/extract"
    mkdir -p "$extract_dir"

    checked_download "${BUN_RELEASE_BASE}/${archive_name}" "$archive_path" "Bun v${BUN_VERSION} (${archive_name})"
    verify_sha256 "$archive_path" "$expected_sha256" "Bun v${BUN_VERSION} (${archive_name})"
    extract_bun_binary "$archive_path" "$target_name" "$extract_dir"

    local candidate="$extract_dir/${target_name}/bun"
    chmod 0755 "$candidate"
    local candidate_version
    candidate_version="$("$candidate" --version 2>&1)" || die "downloaded Bun binary did not run"
    printf '%s\n' "$candidate_version" | grep -Eq "(^|[^0-9])${BUN_VERSION//./\\.}([^0-9]|$)" \
      || die "downloaded Bun binary reported unexpected version: $candidate_version"

    bun_bin_dir="${HOME:?HOME is required}/.bun/bin"
    bun_dest="$bun_bin_dir/bun"
    mkdir -p "$bun_bin_dir"
    chmod 0755 "$bun_bin_dir"
    destination_candidate="$bun_bin_dir/.bun.shipglows.$$"
    cp "$candidate" "$destination_candidate"
    chmod 0755 "$destination_candidate"
    mv -f -- "$destination_candidate" "$bun_dest"
    destination_candidate=""
    ln -sf "$bun_dest" "$bun_bin_dir/bunx"
  )
}

find_bun() {
  if command -v bun >/dev/null 2>&1; then
    command -v bun
    return 0
  fi
  if [ -x "$HOME/.bun/bin/bun" ]; then
    printf '%s\n' "$HOME/.bun/bin/bun"
    return 0
  fi
  return 1
}

bun_bin="$(find_bun || true)"
if [ -z "$bun_bin" ]; then
  echo "Bun not found. Installing pinned Bun v${BUN_VERSION} with SHA-256 verification..." >&2
  install_pinned_bun
  bun_bin="$(find_bun || true)"
fi

if [ -z "$bun_bin" ] || [ ! -x "$bun_bin" ]; then
  echo "Bun install did not expose an executable. Open a new shell or check ~/.bun/bin/bun." >&2
  exit 127
fi

cd "$TUI_DIR"
"$bun_bin" install --frozen-lockfile
mkdir -p node_modules
touch node_modules/.shipglows-tui-install-stamp

quoted_tui_dir="$(printf '%q' "$TUI_DIR")"
cat > "$COMMAND_PATH" <<LAUNCHER
#!/usr/bin/env bash
set -euo pipefail

TUI_DIR=${quoted_tui_dir}

if [ -n "\${BUN_BIN:-}" ] && [ -x "\$BUN_BIN" ]; then
  bun_bin="\$BUN_BIN"
elif command -v bun >/dev/null 2>&1; then
  bun_bin="\$(command -v bun)"
elif [ -x "\$HOME/.bun/bin/bun" ]; then
  bun_bin="\$HOME/.bun/bin/bun"
else
  echo "Bun is required. Re-run: \$TUI_DIR/scripts/install-shipglows-tui.sh" >&2
  exit 127
fi

cd "\$TUI_DIR"
stamp="node_modules/.shipglows-tui-install-stamp"
if [ ! -d node_modules ] || [ ! -f "\$stamp" ] || [ package.json -nt "\$stamp" ] || { [ -f bun.lock ] && [ bun.lock -nt "\$stamp" ]; }; then
  echo "Installing ShipGlows TUI dependencies..." >&2
  "\$bun_bin" install --frozen-lockfile
  mkdir -p node_modules
  touch "\$stamp"
fi

export PATH="\$(dirname "\$bun_bin"):\$PATH"
exec "\$bun_bin" run src/main.ts
LAUNCHER

chmod +x "$COMMAND_PATH"
ln -sf "$COMMAND_PATH" "$BIN_DIR/tui"
ln -sf "$COMMAND_PATH" "$BIN_DIR/sg-tui"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *)
    echo "Note: $BIN_DIR is not in PATH for this shell." >&2
    echo "Add this to your shell profile: export PATH=\"$BIN_DIR:\$PATH\"" >&2
    ;;
esac

echo "ShipGlows TUI command installed:"
echo "  tui"
echo "  shipglows-tui"
echo "  sg-tui"
