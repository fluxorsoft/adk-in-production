"""The repository itself: pins, ports, no secrets, no dashes the style guide forbids."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_pins():
    text = (ROOT / "pyproject.toml").read_text()
    assert '"google-adk[db,eval]==2.17.1"' in text
    assert '"opentelemetry-exporter-otlp-proto-http==1.45.2"' in text   # adk 2.17.1 pins otel <= 1.45.2
    for line in re.findall(r'^\s+"([^"]+)",?$', text, re.M):
        assert "==" in line, f"unpinned dependency: {line}"


def test_every_compose_port_is_local_only():
    compose = (ROOT / "local" / "compose.yaml").read_text()
    ports = re.findall(r'"(\S+:\d+:\d+)"', compose)
    assert ports and all(p.startswith("127.0.0.1:") for p in ports)
    assert ":latest" not in compose


def _tracked():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    return [ROOT / f for f in out if (ROOT / f).is_file()]


def test_no_keys_and_no_dashes_in_tracked_files():
    key = re.compile(r"AIza[0-9A-Za-z_\-]{35}")
    for f in _tracked():
        if f.suffix in (".wav", ".png", ".pcm"):
            continue
        body = f.read_text(encoding="utf-8", errors="ignore")
        assert not key.search(body), f"API key in {f}"
        # Recorded outputs keep the model's own words unaltered, dashes included; everything we write has none.
        if f.name not in ("LICENSE",) and not f.name.endswith(".out.txt"):
            assert "\u2014" not in body and "\u2013" not in body, f"em or en dash in {f}"


def test_importing_the_package_never_fails_on_an_unwritable_work_folder(tmp_path):
    # Cloud Run runs the container as a user that cannot write /app: "Permission denied: '/app/out'" made every
    # request a 500 (build log, chapter 23). A path that cannot be a folder stands in for it here.
    import os
    import sys
    blocker = tmp_path / "not-a-folder"
    blocker.write_text("x")
    env = {**os.environ, "WRENFIELD_WORK": str(blocker)}
    out = subprocess.run([sys.executable, "-c", "from wrenfield import settings; print(settings.WORK)"], cwd=ROOT,
                         env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert "not-a-folder" not in out.stdout


def test_a_fresh_clone_picks_the_linux_venv_path(tmp_path):
    # lib.sh is sourced BEFORE up.sh makes the venv. It once fell back to .venv/Scripts/python (Windows) whenever
    # .venv/bin/python did not exist yet, so the first up.sh on a new Linux VM failed (build log, chapter 30).
    import shutil
    bash = shutil.which("bash")
    if not bash:
        import pytest
        pytest.skip("no bash")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "lib.sh").write_text((ROOT / "scripts" / "lib.sh").read_text(encoding="utf-8"),
                                                 encoding="utf-8")
    out = subprocess.run([bash, "-c", ". scripts/lib.sh; echo \"$PYBIN\""], cwd=tmp_path, capture_output=True,
                         text=True)
    assert out.stdout.strip().endswith("/.venv/bin/python"), out.stdout + out.stderr


def test_policy_agent_429_moves_on_under_adk_eval(monkeypatch):
    """adk eval retries a 429 for minutes unless the request has retry options (build log, chapter 29)."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-not-a-key")
    from wrenfield.agents import policy_answers
    http = policy_answers.build().generate_content_config.http_options
    assert 429 not in http.retry_options.http_status_codes   # a 429 goes straight to the next model
    assert http.timeout and http.timeout <= 120_000
