"""Linux namespace boundary for participant tools and candidate execution."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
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


class Sandbox:
    def __init__(self, scratch, executable=None):
        binary = executable or os.environ.get("ANCOP_BWRAP") or shutil.which("bwrap")
        if sys.platform != "linux" or not binary:
            raise IsolationError("Linux and an available Bubblewrap executable are required")
        self.binary = Path(binary).resolve(strict=True)
        self.scratch = Path(scratch).resolve(strict=True)

    def run(self, workspace, argv, timeout, *, readonly=False, locked=(), entry=None,
            payload=b""):
        workspace = Path(workspace).resolve(strict=True)
        if self.scratch.is_relative_to(workspace):
            raise IsolationError("capture directory must be outside the mounted workspace")
        if len(payload) > 65536:
            raise ValueError("candidate request exceeds 64 KiB")
        if timeout <= 0:
            return ToolResult("timeout", -1, b"", b"", 0)
        with (tempfile.TemporaryFile(dir=self.scratch) as stdin,
              tempfile.TemporaryFile(dir=self.scratch) as stdout,
              tempfile.TemporaryFile(dir=self.scratch) as stderr,
              tempfile.TemporaryFile(dir=self.scratch) as info):
            stdin.write(payload)
            stdin.seek(0)
            command = [
                "/usr/bin/prlimit", "--fsize=1048576:1048576",
                "--as=1073741824:1073741824", "--nproc=128:128", "--",
                str(self.binary), "--unshare-user", "--unshare-pid", "--unshare-ipc",
                "--unshare-net", "--unshare-uts", "--unshare-cgroup", "--disable-userns",
                "--die-with-parent", "--new-session", "--uid", "65534", "--gid", "65534",
                "--cap-drop", "ALL", "--clearenv", "--info-fd", str(info.fileno()),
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
            started = monotonic_ns()
            process = subprocess.Popen(
                [*command, "--", *argv], stdin=stdin, stdout=stdout, stderr=stderr,
                pass_fds=(info.fileno(),), close_fds=True, start_new_session=True,
                env={"PATH": "/usr/bin", "LC_ALL": "C.UTF-8"}, cwd="/",
            )
            status = "exited"
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                status = "timeout"
            finally:
                if process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
            for output in (stdout, stderr, info):
                output.seek(0)
            stdout_bytes = stdout.read()
            stderr_bytes = stderr.read()
            if status == "exited":
                try:
                    receipt = json.load(info)
                    if type(receipt.get("child-pid")) is not int:
                        raise ValueError("missing namespace child")
                except (AttributeError, ValueError):
                    raise IsolationError(stderr_bytes.decode(errors="replace")) from None
            return ToolResult(status, process.returncode, stdout_bytes, stderr_bytes,
                              monotonic_ns() - started)
