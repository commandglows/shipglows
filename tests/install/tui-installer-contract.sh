#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
INSTALLER="$ROOT_DIR/tui/scripts/install-shipglows-tui.sh"

fail() {
    printf 'FAIL: %s\n' "$1" >&2
    exit 1
}

# Static supply-chain contract checks
if grep -Eq 'curl[^|]*\|[[:space:]]*(sudo[[:space:]]+(-E[[:space:]]+)?|)bash' "$INSTALLER"; then
    fail "live curl-to-bash remains in TUI installer"
fi
if grep -Fq 'bun.sh/install' "$INSTALLER"; then
    fail "unpinned bun.sh/install reference remains in TUI installer"
fi
grep -Fq 'BUN_VERSION="1.3.14"' "$INSTALLER" || fail "BUN_VERSION is not pinned to 1.3.14"
grep -Fq 'BUN_LINUX_X64_SHA256="951ee2aee855f08595aeec6225226a298d3fea83a3dcd6465c09cbccdf7e848f"' "$INSTALLER" || fail "missing Linux x64 SHA-256"
grep -Fq 'BUN_LINUX_X64_BASELINE_SHA256="a063908ae08b7852ca10939bbdc6ceed3ddabce8fb9402dce83d65d73b36e6c7"' "$INSTALLER" || fail "missing Linux x64 baseline SHA-256"
grep -Fq 'BUN_LINUX_ARM64_SHA256="a27ffb63a8310375836e0d6f668ae17fa8d8d18b88c37c821c65331973a19a3b"' "$INSTALLER" || fail "missing Linux arm64 SHA-256"
grep -Fq 'BUN_DARWIN_X64_SHA256="4183df3374623e5bab315c547cfa0974533cd457d86b73b639f7a87974cd6633"' "$INSTALLER" || fail "missing Darwin x64 SHA-256"
grep -Fq 'BUN_DARWIN_ARM64_SHA256="d8b96221828ad6f97ac7ac0ab7e95872341af763001e8803e8267652c2652620"' "$INSTALLER" || fail "missing Darwin arm64 SHA-256"

# Prepare isolated mock TUI workspace
TEST_ROOT="$(mktemp -d)"
trap 'rm -rf "$TEST_ROOT"' EXIT

TUI_FIXTURE="$TEST_ROOT/tui"
mkdir -p "$TUI_FIXTURE/scripts" "$TUI_FIXTURE/src"
cp "$INSTALLER" "$TUI_FIXTURE/scripts/install-shipglows-tui.sh"
chmod +x "$TUI_FIXTURE/scripts/install-shipglows-tui.sh"
printf '{"name":"shipglows-tui-test"}\n' > "$TUI_FIXTURE/package.json"
printf '# lock\n' > "$TUI_FIXTURE/bun.lock"
printf 'console.log("ok");\n' > "$TUI_FIXTURE/src/main.ts"

MOCK_BIN="$TEST_ROOT/mock-bin"
mkdir -p "$MOCK_BIN"

cat > "$MOCK_BIN/uname" <<'EOF'
#!/usr/bin/env bash
case "${1:-}" in
  -s) printf '%s\n' "${SG_TEST_OS:-Linux}" ;;
  -m) printf '%s\n' "${SG_TEST_ARCH:-x86_64}" ;;
  *) printf '%s\n' "${SG_TEST_OS:-Linux}" ;;
esac
EOF

cat > "$MOCK_BIN/curl" <<'EOF'
#!/usr/bin/env bash
dest=""
url=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --output) dest="$2"; shift 2 ;;
    -*) shift ;;
    *) url="$1"; shift ;;
  esac
done
[ -n "$dest" ] || exit 2
printf '%s\n' "$url" > "${SG_TEST_URL_CAPTURE:-/dev/null}"
case "${SG_TEST_CURL:-valid}" in
  empty) : > "$dest" ;;
  fail) exit 22 ;;
  *) printf 'fake-zip:%s\n' "$(basename "$url")" > "$dest" ;;
esac
EOF

cat > "$MOCK_BIN/sha256sum" <<'EOF'
#!/usr/bin/env bash
if [ -n "${SG_TEST_SHA:-}" ]; then
  printf '%s  %s\n' "$SG_TEST_SHA" "$1"
  exit 0
fi
case "$(basename "$1")" in
  bun-linux-x64.zip) printf '%s  %s\n' "951ee2aee855f08595aeec6225226a298d3fea83a3dcd6465c09cbccdf7e848f" "$1" ;;
  bun-linux-x64-baseline.zip) printf '%s  %s\n' "a063908ae08b7852ca10939bbdc6ceed3ddabce8fb9402dce83d65d73b36e6c7" "$1" ;;
  bun-linux-aarch64.zip) printf '%s  %s\n' "a27ffb63a8310375836e0d6f668ae17fa8d8d18b88c37c821c65331973a19a3b" "$1" ;;
  bun-darwin-x64.zip) printf '%s  %s\n' "4183df3374623e5bab315c547cfa0974533cd457d86b73b639f7a87974cd6633" "$1" ;;
  bun-darwin-aarch64.zip) printf '%s  %s\n' "d8b96221828ad6f97ac7ac0ab7e95872341af763001e8803e8267652c2652620" "$1" ;;
  *) printf '%s  %s\n' "0000000000000000000000000000000000000000000000000000000000000000" "$1" ;;
esac
EOF

cat > "$MOCK_BIN/unzip" <<'EOF'
#!/usr/bin/env bash
member=""
dest=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    -q|-o) shift ;;
    -d) dest="$2"; shift 2 ;;
    *.zip) shift ;;
    *) member="$1"; shift ;;
  esac
done
[ -n "$dest" ] && [ -n "$member" ] || exit 2
mkdir -p "$dest/$(dirname "$member")"
cat > "$dest/$member" <<BIN
#!/usr/bin/env bash
if [ "\${1:-}" = "--version" ]; then
  printf '%s\n' "${SG_TEST_BUN_VERSION:-1.3.14}"
  exit 0
fi
exit 0
BIN
chmod +x "$dest/$member"
EOF

chmod +x "$MOCK_BIN/uname" "$MOCK_BIN/curl" "$MOCK_BIN/sha256sum" "$MOCK_BIN/unzip"

# Build isolated PATH without any pre-installed real `bun`
CLEAN_PATH="$MOCK_BIN"
for tool in bash env sh mkdir dirname basename grep awk sed tr cp mv chmod rm ln cat touch mktemp; do
    if command -v "$tool" >/dev/null 2>&1; then
        tool_path="$(command -v "$tool")"
        if [ ! -e "$MOCK_BIN/$tool" ]; then
            printf '#!/bin/sh\nexec %q "$@"\n' "$tool_path" > "$MOCK_BIN/$tool"
            chmod +x "$MOCK_BIN/$tool"
        fi
    fi
done

# 1. Valid Linux x86_64 install
HOME1="$TEST_ROOT/home1"
mkdir -p "$HOME1"
URL_CAP1="$TEST_ROOT/url1.txt"
PATH="$CLEAN_PATH" HOME="$HOME1" SG_TEST_URL_CAPTURE="$URL_CAP1" \
    "$TUI_FIXTURE/scripts/install-shipglows-tui.sh" >"$TEST_ROOT/out1" 2>&1
[ -x "$HOME1/.bun/bin/bun" ] || fail "bun binary was not installed"
[ -x "$HOME1/.local/bin/shipglows-tui" ] || fail "shipglows-tui launcher was not created"
[ -e "$HOME1/.local/bin/tui" ] || fail "tui alias was not created"
[ -e "$HOME1/.local/bin/sg-tui" ] || fail "sg-tui alias was not created"
[ -f "$TUI_FIXTURE/node_modules/.shipglows-tui-install-stamp" ] || fail "install stamp was not created"
grep -Fq "https://github.com/oven-sh/bun/releases/download/bun-v1.3.14/" "$URL_CAP1" || fail "download URL was not pinned to bun-v1.3.14"

# 2. Forced baseline Linux x86_64 install
HOME2="$TEST_ROOT/home2"
mkdir -p "$HOME2"
URL_CAP2="$TEST_ROOT/url2.txt"
PATH="$CLEAN_PATH" HOME="$HOME2" SHIPGLOWS_BUN_FORCE_BASELINE=1 SG_TEST_URL_CAPTURE="$URL_CAP2" \
    "$TUI_FIXTURE/scripts/install-shipglows-tui.sh" >/dev/null 2>&1
grep -Fq "bun-linux-x64-baseline.zip" "$URL_CAP2" || fail "baseline x64 target was not selected"

# 3. Checksum mismatch fails closed without installing
HOME3="$TEST_ROOT/home3"
mkdir -p "$HOME3"
if PATH="$CLEAN_PATH" HOME="$HOME3" SG_TEST_SHA="deadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeef" \
    "$TUI_FIXTURE/scripts/install-shipglows-tui.sh" >"$TEST_ROOT/out3" 2>&1; then
    fail "checksum mismatch must fail closed"
fi
[ ! -e "$HOME3/.bun/bin/bun" ] || fail "bun installed despite checksum mismatch"
grep -Fq "checksum mismatch" "$TEST_ROOT/out3" || fail "checksum mismatch error message missing"

# 4. Empty download fails closed
HOME4="$TEST_ROOT/home4"
mkdir -p "$HOME4"
if PATH="$CLEAN_PATH" HOME="$HOME4" SG_TEST_CURL="empty" \
    "$TUI_FIXTURE/scripts/install-shipglows-tui.sh" >"$TEST_ROOT/out4" 2>&1; then
    fail "empty download must fail closed"
fi
[ ! -e "$HOME4/.bun/bin/bun" ] || fail "bun installed despite empty download"

# 5. Unexpected Bun version fails closed
HOME5="$TEST_ROOT/home5"
mkdir -p "$HOME5"
if PATH="$CLEAN_PATH" HOME="$HOME5" SG_TEST_BUN_VERSION="9.9.9" \
    "$TUI_FIXTURE/scripts/install-shipglows-tui.sh" >"$TEST_ROOT/out5" 2>&1; then
    fail "unexpected Bun version must fail closed"
fi
[ ! -e "$HOME5/.bun/bin/bun" ] || fail "bun installed despite version mismatch"

# 6. Unsupported OS/arch fails closed
HOME6="$TEST_ROOT/home6"
mkdir -p "$HOME6"
if PATH="$CLEAN_PATH" HOME="$HOME6" SG_TEST_OS="FreeBSD" SG_TEST_ARCH="riscv64" \
    "$TUI_FIXTURE/scripts/install-shipglows-tui.sh" >"$TEST_ROOT/out6" 2>&1; then
    fail "unsupported platform must fail closed"
fi

# 7. Linux ARM64 install passes
HOME7="$TEST_ROOT/home7"
mkdir -p "$HOME7"
URL_CAP7="$TEST_ROOT/url7.txt"
PATH="$CLEAN_PATH" HOME="$HOME7" SG_TEST_OS="Linux" SG_TEST_ARCH="aarch64" SG_TEST_URL_CAPTURE="$URL_CAP7" \
    "$TUI_FIXTURE/scripts/install-shipglows-tui.sh" >/dev/null 2>&1
[ -x "$HOME7/.bun/bin/bun" ] || fail "Linux ARM64 bun was not installed"
grep -Fq "bun-linux-aarch64.zip" "$URL_CAP7" || fail "ARM64 download URL mismatch"

printf 'TUI installer supply-chain contract passed.\n'
