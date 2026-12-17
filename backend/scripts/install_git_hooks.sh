#!/bin/sh
# Link the repo's versioned git hooks into .git/hooks (worktrees share them).
root=$(git rev-parse --show-toplevel)
hooks=$(git rev-parse --git-common-dir)/hooks
for h in "$root"/backend/scripts/git-hooks/*; do
    ln -sf "$h" "$hooks/$(basename "$h")" && echo "linked $(basename "$h")"
done
