"""#911: the required `web · e2e` check must not die in `Install Chromium`
when the runner's apt mirror is unreachable.

`--with-deps` puts apt on every run, even on a browser-cache hit, and a mirror
that would not resolve for over an hour failed the step after ~10 minutes of
apt timeouts, before any test ran. A retry does not help an outage that long.
On a healthy run every shared library Chromium needs is already on the image,
and apt adds only fonts and pango, so the step bounds the apt attempt and falls
back to installing the browser alone.

The step's own shell runs here against stub `npx` and `timeout` commands.
"""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "check.yml"


def _step() -> dict:
    jobs = yaml.safe_load(WORKFLOW.read_text())["jobs"]
    steps = [s for job in jobs.values() for s in job.get("steps", [])]
    (step,) = [s for s in steps if s.get("name") == "Install Chromium"]
    return step


def _stub(bin_dir: Path, name: str, body: str) -> None:
    path = bin_dir / name
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def _run_step(tmp_path: Path, *, apt_works: bool) -> tuple[int, list[str], str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "calls"
    # `timeout SECS CMD...` → runs CMD (records the bound it was given).
    _stub(bin_dir, "timeout", f'echo "timeout $1" >> {log}; shift; exec "$@"\n')
    # `npx playwright install [--with-deps] chromium`: the apt half fails
    # with apt's exit code when the mirror is down.
    apt_exit = 0 if apt_works else 100
    _stub(
        bin_dir,
        "npx",
        f'echo "npx $*" >> {log}\ncase "$*" in *--with-deps*) exit {apt_exit};; esac\nexit 0\n',
    )
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    result = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", _step()["run"]],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    calls = log.read_text().splitlines() if log.exists() else []
    return result.returncode, calls, result.stdout


def test_an_apt_outage_falls_back_to_the_browser_alone(tmp_path: Path):
    code, calls, out = _run_step(tmp_path, apt_works=False)
    assert code == 0
    assert calls[-1] == "npx playwright install chromium"
    # And says so in the run's annotations, rather than passing silently.
    assert "::warning" in out


def test_a_healthy_run_installs_with_deps_once(tmp_path: Path):
    code, calls, out = _run_step(tmp_path, apt_works=True)
    assert code == 0
    assert [c for c in calls if c.startswith("npx")] == [
        "npx playwright install --with-deps chromium"
    ]
    assert "::warning" not in out


@pytest.mark.parametrize("apt_works", [True, False])
def test_the_apt_attempt_is_bounded_in_minutes(tmp_path: Path, apt_works: bool):
    # Healthy: ~8s (cache hit). The outage cost ~10 minutes of apt timeouts.
    _, calls, _ = _run_step(tmp_path, apt_works=apt_works)
    bounds = [int(c.split()[1]) for c in calls if c.startswith("timeout")]
    assert bounds
    assert all(60 <= b <= 300 for b in bounds)


def test_the_step_cannot_hang_the_job():
    assert 0 < _step()["timeout-minutes"] <= 10
