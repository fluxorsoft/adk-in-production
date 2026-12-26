#!/usr/bin/env bash
# Chapter 5, your first agent: adk run, adk web, any model through LiteLLM, Ollama, and the fallback chain.
# Run from the repo root: bash labs/ch05/run.sh 2>&1 | tee labs/ch05/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"

say "1. adk run: one message to the repairs line (folder labs/ch05/repairs_line, model chain from settings)"
t=$(now)
(cd labs/ch05 && py -m google.adk.cli run repairs_line \
  "Hi, I'm at 14 Example Road, AB1 2CD. Water is pouring through my kitchen ceiling light." 2>&1 | grep -v "^Log setup\|^To access latest log\|tail -F")
echo "adk run took $(( $(now) - t )) s"

say "2. adk web: the same agent behind the development server (the browser page uses this API)"
bash labs/ch05/web_check.sh

say "3. any model, a local model, and the fallback chain"
py labs/ch05/models.py
