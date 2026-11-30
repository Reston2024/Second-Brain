#!/usr/bin/env bash
# Build a synthetic vault for the verify skill (no real vault data). Prints its path.
set -euo pipefail
v="$(mktemp -d)/vault"
mkdir -p "$v/Conversations" "$v/20-Projects" "$v/70-Connections" "$v/_meta/index"
cat > "$v/Conversations/2026-12-02 Verify [v1].md" <<'EOF'
---
source_conversation_id: v1
---
## Human — 2026-12-02T09:00

The dream pass must keep raw transcripts untouched and only propose changes for review.
EOF
for i in 3 4 5 6; do
  printf -- '---\nsource_conversation_id: v%s\n---\n## Human — 2026-12-0%sT09:00\n\nFiller conversation number %s about nothing in particular.\n' "$i" "$i" "$i" \
    > "$v/Conversations/2026-12-0$i Filler [v$i].md"
done
printf -- '---\nmaturity: seed\n---\nnote\n' > "$v/20-Projects/Seed.md"
printf 'stand-in' > "$v/_meta/index/vault.duckdb.keep"
echo "$v"
