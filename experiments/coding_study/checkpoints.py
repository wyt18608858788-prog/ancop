"""Exclusive seals in the operator store, outside the participant mount."""

import base64
import json
import os
from pathlib import Path, PurePosixPath
import stat
import tempfile

from .study import canonical, digest


OMIT = {".git", ".venv", "__pycache__"}
MAX_FILES = 1024
MAX_BYTES = 8 * 1024 * 1024


def publish(path, value):
    """Write complete JSON before atomically claiming its permanent name."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(canonical(value))
            output.flush()
            os.fsync(output.fileno())
            if os.name == "posix":
                os.fchmod(output.fileno(), 0o400)
            output.close()
            os.link(temporary, path)
        finally:
            temporary.unlink()


def files_in(workspace):
    workspace = Path(workspace)
    if workspace.resolve(strict=True) != workspace or not workspace.is_dir():
        raise ValueError("expected an ordinary workspace directory")
    files, size = {}, 0
    for root, directories, names in os.walk(workspace, followlinks=False):
        directories[:] = sorted(set(directories) - OMIT)
        for name in (*directories, *sorted(set(names) - OMIT)):
            path = Path(root, name)
            info = path.lstat()
            if (path.is_symlink() or getattr(info, "st_file_attributes", 0)
                    & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                raise ValueError("workspace contains a link")
            if stat.S_ISDIR(info.st_mode):
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("workspace contains a non-ordinary or hard-linked file")
            size += info.st_size
            if size > MAX_BYTES or len(files) >= MAX_FILES:
                raise ValueError("workspace exceeds checkpoint storage limits")
            files[path.relative_to(workspace).as_posix()] = path.read_bytes()
    return files


def seal(directory, phase, assignment, workspace, elapsed_ns, *, declared):
    if phase not in ("first", "final"):
        raise ValueError("invalid checkpoint phase")
    files = {name: base64.b64encode(data).decode("ascii")
             for name, data in files_in(workspace).items()}
    body = {"run_id": assignment, "phase": phase, "elapsed_ns": elapsed_ns,
            "declared": declared, "files": files}
    receipt = {"sha256": digest(canonical(body)), "elapsed_ns": elapsed_ns,
               "declared": declared}
    publish(directory / f"{phase}.json", body)
    return receipt


def restore(directory, phase, assignment, receipt, destination):
    raw = (directory / f"{phase}.json").read_bytes()
    if digest(raw) != receipt["sha256"]:
        raise ValueError("checkpoint digest mismatch")
    body = json.loads(raw)
    if (body["run_id"] != assignment or body["phase"] != phase
            or body["elapsed_ns"] != receipt["elapsed_ns"] or body["declared"] != receipt["declared"]):
        raise ValueError("checkpoint identity mismatch")
    for name, data in body["files"].items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or "\\" in name:
            raise ValueError("unsafe checkpoint member")
        target = destination.joinpath(*relative.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(base64.b64decode(data, validate=True))
