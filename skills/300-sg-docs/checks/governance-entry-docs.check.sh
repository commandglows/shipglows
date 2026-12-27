# shipglows-check: v1
# id: governance-entry-docs
# version: 1.0.0
# dimension: documentation
# paths: README.md,PITCH.md,shipglows_data/technical/context.md

missing=0
names=""
for rel in README.md PITCH.md shipglows_data/technical/context.md; do
  if [ ! -s "/workspace/$rel" ]; then
    missing=$((missing + 1))
    if [ -z "$names" ]; then
      names="$rel"
    else
      names="$names, $rel"
    fi
  fi
done

if [ "$missing" -gt 0 ]; then
  printf 'warning\t%d\tMissing or empty entry document(s): %s\n' "$missing" "$names"
else
  printf 'healthy\t0\tCore entry documents (README, PITCH, context) are present and non-empty.\n'
fi
