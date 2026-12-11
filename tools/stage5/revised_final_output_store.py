"""Directory-handle-anchored, create-only final-unit publication on Linux.

The repository root, its ancestors, and the approved output subtree must be
protected from hostile same-UID renaming while a unit is running. Directory
handles prevent pathname redirection by symlinks and detect swaps at checked
boundaries; Linux renameat2 still names the source entry, so an adversary with
write access to the held raw directory could race that final syscall.
Every component below that root is opened with O_NOFOLLOW and held by descriptor;
stage writes use its descriptor, and publication uses renameat2 on the held raw
directory. This module has no experiment or authorization entry point.
"""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import stat

from string_isonoise.exceptions import ConfigurationError


DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
RENAME_NOREPLACE = 1
APPROVED_RELATIVE_OUTPUT = Path("results/stage5/g2f600/revised-reserved-final-execution")


def fd_path(fd: int) -> Path:
    """Procfs access to the held directory, for existing read-only validators."""
    return Path(f"/proc/self/fd/{fd}")


def _same_inode(left: os.stat_result, right: os.stat_result) -> bool:
    return left.st_dev == right.st_dev and left.st_ino == right.st_ino


class FinalOutputStore:
    def __init__(self, root: Path, output: Path, *, create: bool = False):
        self.root = Path(root)
        self.output = Path(output)
        try:
            self.relative = self.output.relative_to(self.root)
        except ValueError as exc:
            raise ConfigurationError("Final output is outside the approved repository") from exc
        if self.relative != APPROVED_RELATIVE_OUTPUT:
            raise ConfigurationError("Unapproved final output namespace")
        self._fds: list[int] = []
        self.raw_fd: int | None = None
        self.create = create

    def __enter__(self):
        try:
            parent = os.open(self.root, DIR_FLAGS)
            self._fds.append(parent)
            for part in (*self.relative.parts, "raw"):
                if self.create:
                    try:
                        os.mkdir(part, mode=0o700, dir_fd=parent)
                    except FileExistsError:
                        pass
                child = os.open(part, DIR_FLAGS, dir_fd=parent)
                self._fds.append(child)
                parent = child
            self.raw_fd = parent
            self.require_current()
            return self
        except BaseException as exc:
            self.__exit__(None, None, None)
            if isinstance(exc, OSError):
                raise ConfigurationError("Missing, redirected or unsafe final output ancestry") from exc
            raise

    def __exit__(self, *_):
        for fd in reversed(self._fds):
            os.close(fd)
        self._fds.clear()
        self.raw_fd = None

    def require_current(self) -> None:
        """Reject a swapped pathname; operations themselves remain fd-anchored."""
        if self.raw_fd is None:
            raise ConfigurationError("Final output namespace is not open")
        absolute = self.root
        for part, held in zip((*self.relative.parts, "raw"), self._fds[1:]):
            absolute = absolute / part
            if absolute.is_symlink() or not _same_inode(os.stat(absolute, follow_symlinks=False),
                                                        os.fstat(held)):
                raise ConfigurationError("Final output namespace was redirected")

    def _entry(self, name: str):
        if not name or name in {".", ".."} or "/" in name or "\0" in name:
            raise ConfigurationError("Unsafe final-unit directory name")
        try:
            return os.stat(name, dir_fd=self.raw_fd, follow_symlinks=False)
        except FileNotFoundError:
            return None

    def open_existing(self, unit_id: str) -> int | None:
        current = self._entry(unit_id)
        if current is None:
            return None
        if not stat.S_ISDIR(current.st_mode):
            raise ConfigurationError("Existing final-unit result is not a directory")
        fd = os.open(unit_id, DIR_FLAGS, dir_fd=self.raw_fd)
        if not _same_inode(current, os.fstat(fd)):
            os.close(fd)
            raise ConfigurationError("Final result changed while opening")
        return fd

    def create_stage(self, unit_id: str) -> tuple[str, int]:
        name = f".{unit_id}.stage"
        self.require_current()
        if self._entry(name) is not None or self._entry(unit_id) is not None:
            raise ConfigurationError("Existing final result or partial attempt blocks publication")
        os.mkdir(name, mode=0o700, dir_fd=self.raw_fd)
        fd = os.open(name, DIR_FLAGS, dir_fd=self.raw_fd)
        self.require_stage(name, fd)
        return name, fd

    def require_stage(self, name: str, fd: int) -> None:
        self.require_current()
        current = self._entry(name)
        if current is None or not stat.S_ISDIR(current.st_mode) or not _same_inode(current, os.fstat(fd)):
            raise ConfigurationError("Final staging directory was replaced")

    def publish(self, stage_name: str, stage_fd: int, unit_id: str) -> None:
        self.require_stage(stage_name, stage_fd)
        if self._entry(unit_id) is not None:
            raise ConfigurationError("Final result already exists")
        os.fsync(stage_fd)
        libc = ctypes.CDLL(None, use_errno=True)
        renameat2 = libc.renameat2
        renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                              ctypes.c_char_p, ctypes.c_uint]
        renameat2.restype = ctypes.c_int
        if renameat2(self.raw_fd, os.fsencode(stage_name), self.raw_fd,
                     os.fsencode(unit_id), RENAME_NOREPLACE) != 0:
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code), unit_id)
        os.fsync(self.raw_fd)


def require_handoff(raw_fd: int, stage_fd: int, output: Path, unit_id: str) -> Path:
    """Child accepts only inherited handles still naming the approved stage."""
    stage_name = f".{unit_id}.stage"
    root = Path(output).parents[3]
    with FinalOutputStore(root, output) as verified:
        if not _same_inode(os.fstat(verified.raw_fd), os.fstat(raw_fd)):
            raise ConfigurationError("Final child raw directory identity differs")
    current = os.stat(stage_name, dir_fd=raw_fd, follow_symlinks=False)
    if not stat.S_ISDIR(current.st_mode) or not _same_inode(current, os.fstat(stage_fd)):
        raise ConfigurationError("Final child staging identity differs")
    return fd_path(stage_fd)
