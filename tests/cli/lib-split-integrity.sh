#!/bin/bash

# Structural integrity of the cli/lib.sh split into cli/lib/NN-*.sh modules.
# cli/lib.sh is a thin loader; its body lives in contiguous slices of the former
# single file. This checks the loader/module contract and that sourcing still
# defines exactly the functions recorded before the split.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
LOADER="$REPO_ROOT/cli/lib.sh"
MODULE_DIR="$REPO_ROOT/cli/lib"
FIXTURE="$SCRIPT_DIR/fixtures/lib-functions.txt"

failures=0
pass() { printf 'PASS: %s\n' "$1"; }
fail() { printf 'FAIL: %s\n' "$1" >&2; failures=$((failures + 1)); }

# Module names in the order the loader sources them.
mapfile -t loader_modules < <(
    sed -n '/^for _sg_lib_module in/,/^do$/p' "$LOADER" |
        grep -oE '^[[:space:]]+[0-9]{2}-[A-Za-z0-9-]+' | sed -E 's/^[[:space:]]+//'
)
[ "${#loader_modules[@]}" -gt 0 ] && pass "loader lists ${#loader_modules[@]} modules" || fail "loader lists no modules"

missing=0
for module in "${loader_modules[@]}"; do
    [ -f "$MODULE_DIR/$module.sh" ] || { fail "module listed in loader is missing: $module.sh"; missing=1; }
done
[ "$missing" -eq 0 ] && pass "every module listed in the loader exists"

mapfile -t disk_modules < <(cd "$MODULE_DIR" && LC_ALL=C ls -1 -- *.sh 2>/dev/null | sed 's/\.sh$//')
sorted_loader="$(printf '%s\n' "${loader_modules[@]}" | LC_ALL=C sort)"
[ "$(printf '%s\n' "${loader_modules[@]}")" = "$sorted_loader" ] && pass "loader order equals sorted order" || fail "loader order differs from sorted order"
[ "$(printf '%s\n' "${disk_modules[@]}")" = "$sorted_loader" ] && pass "cli/lib/*.sh equals the loader list (no unlisted module)" || fail "cli/lib/*.sh differs from the loader list"

# Function definitions: none defined twice, except the known ui_back_label pair.
duplicates="$(
    for module in "${loader_modules[@]}"; do
        grep -ohE '^[A-Za-z_][A-Za-z0-9_:.-]*\(\) *\{' "$MODULE_DIR/$module.sh" | sed -E 's/\(\).*//'
    done | LC_ALL=C sort | uniq -d | grep -vx 'ui_back_label'
)"
[ -z "$duplicates" ] && pass "no function defined twice (ui_back_label pair excepted)" || fail "functions defined twice: $(printf '%s ' $duplicates)"
ui_back_label_defs="$(grep -c '^ui_back_label() *{' "$MODULE_DIR/02-ui.sh")"
[ "$ui_back_label_defs" = "2" ] && pass "ui_back_label keeps its two known definitions in 02-ui.sh" || fail "ui_back_label definitions in 02-ui.sh: $ui_back_label_defs (expected 2)"

syntax_ok=1
for file in "$LOADER" "$MODULE_DIR"/*.sh; do
    bash -n "$file" 2>/dev/null || { fail "bash -n failed: $file"; syntax_ok=0; }
done
[ "$syntax_ok" -eq 1 ] && pass "bash -n passes on the loader and every module"

# Function set after sourcing equals the list generated from the pre-split file.
tmp_home="$(mktemp -d)"
trap 'rm -rf "$tmp_home" "${copy_dir:-}"' EXIT
actual_functions="$(
    env -i HOME="$tmp_home" PATH="$PATH" bash --noprofile --norc -c '
        source "$1/cli/lib.sh" >/dev/null 2>&1 || exit 97
        declare -F | sed "s/^declare -f //"
    ' _ "$REPO_ROOT" | LC_ALL=C sort
)"
if [ -z "$actual_functions" ]; then
    fail "sourcing cli/lib.sh in a clean shell failed"
elif diff <(printf '%s\n' "$actual_functions") "$FIXTURE" >/dev/null; then
    pass "function set after sourcing equals tests/cli/fixtures/lib-functions.txt ($(wc -l < "$FIXTURE" | tr -d ' ') functions)"
else
    fail "function set differs from tests/cli/fixtures/lib-functions.txt"
    diff <(printf '%s\n' "$actual_functions") "$FIXTURE" | head -20 >&2
fi

# A missing module must fail loudly, not load a partial library.
copy_dir="$(mktemp -d)"
mkdir -p "$copy_dir/cli"
cp "$REPO_ROOT"/cli/*.sh "$REPO_ROOT"/cli/*.py "$copy_dir/cli/" 2>/dev/null
cp -R "$MODULE_DIR" "$copy_dir/cli/lib"
rm -f "$copy_dir/cli/lib/${loader_modules[0]}.sh"
missing_output="$(env -i HOME="$tmp_home" PATH="$PATH" bash --noprofile --norc -c 'source "$1/cli/lib.sh"; echo "rc=$?"' _ "$copy_dir" 2>&1)"
if printf '%s' "$missing_output" | grep -q 'library module missing' && printf '%s' "$missing_output" | grep -q 'rc=1'; then
    pass "a missing module stops the load with a clear message"
else
    fail "a missing module did not fail clearly: $missing_output"
fi

printf '\n%s failure(s)\n' "$failures"
[ "$failures" -eq 0 ]
