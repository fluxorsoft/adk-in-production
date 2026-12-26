#!/usr/bin/env bash
# Chapter 17, identity and OAuth consent with Keycloak 26.4: the surveyor signs off as themselves.
# Run from the repo root: bash labs/ch17/run.sh 2>&1 | tee labs/ch17/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
q() { grep -v "EXPERIMENTAL\|^  check()"; }
say "1. a fresh realm, the client as it is often first made (least privilege, no scope mappings)"
py labs/ch17/signoff_identity.py setup 2>&1 | q
say "2. the real surveyor signs off: are the roles in the token?"
py labs/ch17/signoff_identity.py surveyor7 accept 2>&1 | q
say "3. the fix that keeps least privilege: map only the two repairs roles into the client's scope"
py labs/ch17/signoff_identity.py scope 2>&1 | q
say "4. surveyor accepts, call handler accepts, surveyor declines"
py labs/ch17/signoff_identity.py surveyor7 accept 2>&1 | q
py labs/ch17/signoff_identity.py handler1 accept 2>&1 | q
py labs/ch17/signoff_identity.py surveyor7 deny 2>&1 | q
