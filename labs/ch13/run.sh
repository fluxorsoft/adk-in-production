#!/usr/bin/env bash
# Chapter 13, dynamic workflows and long jobs: fan-out, retry, timeout, rerun on resume, cancel, resume. No model calls.
# Run from the repo root: bash labs/ch13/run.sh 2>&1 | tee labs/ch13/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
say "what ADK 2.17.1 has for long jobs (read from the installed source)"
py - <<'PY'
import inspect
from google.adk import Runner
from google.adk.workflow import RetryConfig, node
from google.adk.apps.app import ResumabilityConfig
print("  node(...) options:", ", ".join(p for p in inspect.signature(node).parameters if p != "node_like"))
print("  RetryConfig fields:", ", ".join(RetryConfig.model_fields))
print("  Runner.run_async options:", ", ".join(p for p in inspect.signature(Runner.run_async).parameters if p != "self"))
print("  Runner has rewind_async:", hasattr(Runner, "rewind_async"), "| ResumabilityConfig:", list(ResumabilityConfig.model_fields))
PY
say "seven behaviours, live"
py labs/ch13/longjobs.py 2>&1 | grep -v "EXPERIMENTAL\|^  check()"
