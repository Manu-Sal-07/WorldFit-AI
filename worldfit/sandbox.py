"""Starts the child process with a clean environment, a time limit and a temp folder."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

CHILD = Path(__file__).with_name("_child.py")
TIMEOUT_SECONDS = 90
# API keys must never reach AI-written code, so only these variables are passed on.
SAFE_ENV = ("PATH", "SYSTEMROOT", "WINDIR", "LANG")


def run_solution(code, tester, offline, timeout=TIMEOUT_SECONDS):
    # Windows cannot delete a database the solution left open, hence ignore_cleanup_errors.
    with tempfile.TemporaryDirectory(prefix="worldfit_", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp).resolve()
        workdir = base / "work"
        workdir.mkdir()
        (workdir / "solution.py").write_text(code, encoding="utf-8")
        result_path = workdir / "_result.json"
        job = {"workdir": str(workdir), "solution": str(workdir / "solution.py"),
               "tester": str(tester), "offline": offline, "result": str(result_path)}
        (base / "job.json").write_text(json.dumps(job), encoding="utf-8")
        env = {k: os.environ[k] for k in SAFE_ENV if k in os.environ}
        env.update(TMP=str(workdir), TEMP=str(workdir), TMPDIR=str(workdir))
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-B", "-X", "utf8", str(CHILD), str(base / "job.json")],
                cwd=workdir, env=env, timeout=timeout, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except subprocess.TimeoutExpired:
            return {"crash": f"did not finish within {timeout} seconds"}
        if not result_path.exists():
            tail = proc.stderr.decode("utf-8", "replace").strip()[-300:]
            return {"crash": f"process ended without a result (exit {proc.returncode}): {tail}"}
        return json.loads(result_path.read_text(encoding="utf-8"))
