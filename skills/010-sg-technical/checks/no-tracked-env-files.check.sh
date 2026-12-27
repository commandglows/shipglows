# shipglows-check: v1
# id: no-tracked-env-files
# version: 1.0.0
# dimension: security
# paths: .env,.env.*

found=0
names=""
for f in /workspace/.env /workspace/.env.*; do
  [ -e "$f" ] || continue
  base="$(basename "$f")"
  case "$base" in
    .env.example|.env.sample|.env.template|.env.dist) continue ;;
  esac
  found=$((found + 1))
  if [ -z "$names" ]; then
    names="$base"
  else
    names="$names, $base"
  fi
done

if [ "$found" -gt 0 ]; then
  printf 'critical\t%d\tReal environment file(s) present at repo root: %s\n' "$found" "$names"
else
  printf 'healthy\t0\tNo real environment file found at repo root.\n'
fi
