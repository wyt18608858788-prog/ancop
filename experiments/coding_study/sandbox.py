"""Linux namespace boundary for participant tools and candidate execution."""

from dataclasses import dataclass
import os
from pathlib import Path
from secrets import token_hex
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
from time import monotonic_ns


@dataclass(frozen=True)
class ToolResult:
    status: str
    returncode: int
    stdout: bytes
    stderr: bytes
    wall_ns: int


class IsolationError(RuntimeError):
    """The sandbox could not be established."""


BOOTSTRAP = (
    "import os,sys; "
    "os.write(2, sys.argv[1].encode() + b'\\n'); "
    "os.execvp(sys.argv[2], sys.argv[2:])"
)


def observe(process, deadline, marker, case_timeout_ns=None):
    """Read the startup acknowledgement from a pipe the child cannot rewind."""
    stderr = bytearray()
    expiration = "watchdog" if case_timeout_ns is not None else "timeout"
    with selectors.DefaultSelector() as selector:
        selector.register(process.stderr, selectors.EVENT_READ)
        while True:
            remaining = (deadline - monotonic_ns()) / 1e9
            if remaining <= 0 or not selector.select(remaining):
                return expiration, bytes(stderr)
            block = os.read(process.stderr.fileno(), 65536)
            if not block:
                break
            stderr.extend(block[:max(0, 65536 - len(stderr))])
            if case_timeout_ns is not None:
                acknowledgement, separator, _ = stderr.partition(b"\n")
                if separator and acknowledgement == marker:
                    case_deadline = monotonic_ns() + case_timeout_ns
                    if case_deadline < deadline:
                        deadline, expiration = case_deadline, "timeout"
                    case_timeout_ns = None
    remaining = max(0, (deadline - monotonic_ns()) / 1e9)
    try:
        process.wait(timeout=remaining)
    except subprocess.TimeoutExpired:
        return expiration, bytes(stderr)
    return "exited", bytes(stderr)


class Sandbox:
    def __init__(self, scratch, executable=None):
        binary = executable or os.environ.get("ANCOP_BWRAP") or shutil.which("bwrap")
        if sys.platform != "linux" or not binary:
            raise IsolationError("Linux and an available Bubblewrap executable are required")
        self.binary = Path(binary).resolve(strict=True)
        self.scratch = Path(scratch).resolve(strict=True)

    def run(self, workspace, argv, timeout, *, readonly=False, locked=(), entry=None,
            payload=b"", watchdog_ns=None):
        workspace = Path(workspace).resolve(strict=True)
        if self.scratch.is_relative_to(workspace):
            raise IsolationError("capture directory must be outside the mounted workspace")
        if len(payload) > 65536:
            raise ValueError("candidate request exceeds 64 KiB")
        if timeout <= 0:
            return ToolResult("timeout", -1, b"", b"", 0)
        with (tempfile.TemporaryFile(dir=self.scratch) as stdin,
              tempfile.TemporaryFile(dir=self.scratch) as stdout):
            stdin.write(payload)
            stdin.seek(0)
            command = [
                "/usr/bin/prlimit", "--fsize=1048576:1048576",
                "--as=1073741824:1073741824", "--nproc=128:128", "--",
                str(self.binary), "--unshare-user", "--unshare-pid", "--unshare-ipc",
                "--unshare-net", "--unshare-uts", "--unshare-cgroup", "--disable-userns",
                "--die-with-parent", "--new-session", "--uid", "65534", "--gid", "65534",
                "--cap-drop", "ALL", "--clearenv",
                "--ro-bind", "/usr/bin", "/usr/bin", "--ro-bind", "/usr/lib", "/usr/lib",
                "--ro-bind", "/usr/lib64", "/usr/lib64", "--symlink", "usr/bin", "/bin",
                "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
                "--proc", "/proc", "--dev", "/dev", "--size", "16777216", "--tmpfs", "/tmp",
                "--setenv", "HOME", "/tmp", "--setenv", "PATH", "/usr/bin",
                "--setenv", "LC_ALL", "C.UTF-8", "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
                "--ro-bind" if readonly else "--bind", str(workspace), "/work", "--chdir", "/work",
            ]
            for name in locked:
                source = workspace / name
                if source.resolve(strict=True) != source:
                    raise IsolationError("locked treatment path is not an ordinary file or directory")
                command.extend(("--ro-bind", str(source), f"/work/{name}"))
            if entry is not None:
                command.extend(("--ro-bind", str(Path(entry).resolve(strict=True)), "/runner.py"))
            marker = token_hex(16)
            started = monotonic_ns()
            timeout_ns = int(timeout * 1e9)
            if watchdog_ns is not None and started >= watchdog_ns:
                return ToolResult("watchdog", -1, b"", b"", 0)
            process = subprocess.Popen(
                [*command, "--", "/usr/bin/python3", "-I", "-B", "-c", BOOTSTRAP, marker, *argv],
                stdin=stdin, stdout=stdout, stderr=subprocess.PIPE,
                close_fds=True, start_new_session=True,
                env={"PATH": "/usr/bin", "LC_ALL": "C.UTF-8"}, cwd="/",
            )
            try:
                if watchdog_ns is None:
                    status, stderr = observe(process, started + timeout_ns, marker.encode())
                else:
                    status, stderr = observe(process, watchdog_ns, marker.encode(), timeout_ns)
            finally:
                if process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
                process.stderr.close()
            acknowledgement, separator, diagnostics = stderr.partition(b"\n")
            if not separator or acknowledgement != marker.encode():
                if status != "watchdog":
                    raise IsolationError(stderr.decode(errors="replace") or "sandbox never started")
                diagnostics = stderr
            stdout.seek(0)
            return ToolResult(status, process.returncode, stdout.read(), diagnostics,
                              monotonic_ns() - started)
