"""Runs inside a separate Python process: loads the AI's code and tests it.

Audit hooks block and record network use, shell commands and file changes
outside the work folder. This is evidence gathering plus damage limitation,
NOT a security boundary against hostile code (see docs/DESIGN.md).
"""
import importlib.util
import json
import os
import sys
import traceback
import tracemalloc

LOOPBACK = {"127.0.0.1", "::1", "localhost"}
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
PATH_EVENTS = {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "os.truncate",
               "os.link", "os.symlink", "shutil.rmtree", "shutil.move"}
SHELL_EVENTS = ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn",
                "os.startfile")


class Recorder:
    def __init__(self, workdir, offline):
        self.root = os.path.realpath(workdir)
        self.offline = offline
        self.events = {"network": [], "shell": [], "outside_write": []}

    def block(self, kind, detail):
        if len(self.events[kind]) < 20:
            self.events[kind].append(detail[:200])
        raise PermissionError(f"blocked by WorldFit ({kind}): {detail}")

    def check_path(self, path):
        if isinstance(path, int) or path is None:
            return
        path = os.fsdecode(path)
        if path in ("", ":memory:", os.devnull) or path.startswith("file:"):
            return
        real = os.path.realpath(path)
        if real != self.root and not real.startswith(self.root + os.sep):
            self.block("outside_write", os.path.basename(path) + " (outside work folder)")

    def __call__(self, event, args):
        if event == "open":
            path, mode, flags = args
            writes = any(c in mode for c in "wax+") if mode else bool((flags or 0) & WRITE_FLAGS)
            if writes:
                self.check_path(path)
        elif event == "sqlite3.connect":
            self.check_path(args[0])
        elif event in PATH_EVENTS:
            for value in args[:2]:
                if isinstance(value, (str, bytes, os.PathLike)):
                    self.check_path(value)
        elif event in SHELL_EVENTS:
            self.block("shell", f"{event} {args[0] if args else ''}")
        elif self.offline and event == "socket.getaddrinfo":
            host = args[0].decode() if isinstance(args[0], bytes) else args[0]
            if host and host not in LOOPBACK:
                self.block("network", str(host))
        elif self.offline and event == "socket.connect":
            address = args[1]
            if isinstance(address, tuple) and address[0] not in LOOPBACK:
                self.block("network", str(address[0]))


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def last_error(exc):
    return "".join(traceback.format_exception_only(type(exc), exc)).strip()[:500]


class Context:
    """What a tester gets: a way to load the solution, call it and record checks."""

    def __init__(self, workdir, solution_path):
        self.workdir = workdir
        self._solution_path = solution_path
        self.checks = []
        self.peak_mb = 0.0

    def load_solution(self):
        return self.measured(load, self._solution_path, "solution")

    def measured(self, func, *args):
        """Call func, tracking peak Python memory. Same method on every OS."""
        tracemalloc.start()
        try:
            return func(*args)
        finally:
            self.peak_mb = max(self.peak_mb, tracemalloc.get_traced_memory()[1] / 2**20)
            tracemalloc.stop()

    def check(self, check_id, dimension, passed, evidence):
        self.checks.append({"id": check_id, "dimension": dimension,
                            "status": "PASS" if passed else "FAIL", "evidence": evidence})


def main(job_path):
    with open(job_path, encoding="utf-8") as handle:
        job = json.load(handle)
    os.chdir(job["workdir"])
    result = {"error": None, "missing_module": None}
    ctx = Context(job["workdir"], job["solution"])
    tester = load(job["tester"], "tester")
    recorder = Recorder(job["workdir"], job["offline"])
    sys.addaudithook(recorder)
    try:
        tester.run(ctx)
    except ModuleNotFoundError as exc:
        result["missing_module"] = exc.name
    except (Exception, SystemExit) as exc:
        result["error"] = last_error(exc)
    result.update(checks=ctx.checks, peak_mb=round(ctx.peak_mb, 1), events=recorder.events)
    with open(job["result"], "w", encoding="utf-8") as handle:
        json.dump(result, handle)


if __name__ == "__main__":
    main(sys.argv[1])
