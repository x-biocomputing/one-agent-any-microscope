#!/bin/sh
# Copy the website to its public repository: agent/publish_site.sh "what changed"
set -e
cd "$(dirname "$0")/.."
cp docs/index.html docs/agent-view.jpg docs/card.jpg hosted/
cd hosted; git add -A; git commit -qm "${1:-Update}"; git push -q; git log --oneline | head -1
