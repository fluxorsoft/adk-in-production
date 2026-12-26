#!/usr/bin/env bash
# Chapter 14, the live repairs line by voice (Gemini Live API on the free tier). Needs ffmpeg and a key.
# Run from the repo root: bash labs/ch14/run.sh 2>&1 | tee labs/ch14/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
q() { grep -v "EXPERIMENTAL\|^  check()"; }
say "1. the boiler call (a routine report)"
py labs/ch14/voice.py new boiler 2>&1 | q
say "2. the gas call with spike 1's instruction: who does the agent say the caller is going to?"
py labs/ch14/voice.py old gas 2>&1 | q
say "3. first fix: the tool returns the words to say (event order printed)"
py labs/ch14/voice.py tool gas gemini-3.8-live --debug 2>&1 | q | grep -v "debug.*partial"
say "4. second fix: the exact words in the instruction"
py labs/ch14/voice.py new gas 2>&1 | q
