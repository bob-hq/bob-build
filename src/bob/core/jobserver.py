import os
import re
import stat
import subprocess
import sys
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from logging import getLogger
from pathlib import Path

import rich_click as click
from ninja import BIN_DIR as NINJA_BIN_DIR

from bob.core.external import jobserver_pool

logger = getLogger(__name__)


def _parse_descriptors(auth: str) -> list[int] | None:
    if re.fullmatch(r"-?\d+,-?\d+", auth) is None:
        return None

    return [int(descriptor) for descriptor in auth.split(",")]


def _find_running_jobserver() -> str | None:
    auth = None
    for flag in os.environ.get("MAKEFLAGS", "").split():
        name, _, value = flag.partition("=")
        if name in ("--jobserver-auth", "--jobserver-fds"):
            auth = value

    if auth is None:
        return None

    descriptors = _parse_descriptors(auth)
    if descriptors is not None and min(descriptors) < 0:
        return None

    return auth


def _find_pipe_problem(descriptors: list[int]) -> str | None:
    ninja_version = subprocess.check_output(
        [Path(NINJA_BIN_DIR) / "ninja", "--version"], text=True
    ).strip()
    if "jobserver-pipe" not in ninja_version:
        return f"Ninja {ninja_version} only supports fifo jobservers, not pipes"

    for descriptor in descriptors:
        try:
            mode = os.fstat(descriptor).st_mode
        except OSError as error:
            return (
                f"file descriptor {descriptor} isn't open ({error.strerror}), maybe"
                " since the Makefile recipe that runs Bob doesn't start with `+`"
            )

        if not stat.S_ISFIFO(mode):
            return f"file descriptor {descriptor} isn't a pipe"

    return None


def _find_fifo_problem(path: Path) -> str | None:
    if not path.is_fifo():
        return f"there is no fifo at {path}"

    if not os.access(path, os.R_OK | os.W_OK):
        return f"{path} isn't readable and writable"

    return None


def _find_jobserver_problem(auth: str) -> str | None:
    make_options = os.environ["MAKEFLAGS"].split()[0]
    if not make_options.startswith("-") and "n" in make_options:
        return "Ninja ignores the jobserver of `make -n`"

    descriptors = _parse_descriptors(auth)
    if descriptors is not None:
        return _find_pipe_problem(descriptors)

    if auth.startswith("fifo:"):
        return _find_fifo_problem(Path(auth.removeprefix("fifo:")))

    return "Ninja only supports `fifo:PATH` and `READ,WRITE` jobservers"


def has_usable_jobserver(ignore_invalid: bool) -> bool:
    if sys.platform == "win32" or sys.platform == "cygwin":
        return False

    auth = _find_running_jobserver()
    if auth is None:
        return False

    problem = _find_jobserver_problem(auth)
    if problem is None:
        return True

    if not ignore_invalid:
        raise click.ClickException(
            f'Expected the running jobserver "{auth}" (from MAKEFLAGS) to work with'
            f" Ninja, but {problem}. Fix it, use `-j` or `--no-jobserver` to build"
            " without it, or `--ignore-invalid-jobserver` to start another."
        )

    logger.warning(
        f'Ignoring the running jobserver "{auth}" and starting another: {problem}'
    )
    return False


def _restore_makeflags(original: str | None) -> None:
    if original is None:
        os.environ.pop("MAKEFLAGS", None)
    else:
        os.environ["MAKEFLAGS"] = original


@contextmanager
def jobserver(jobs: int) -> Generator[None]:
    if jobs <= 0:
        raise ValueError("Cannot run a jobserver with non-positive jobs!")

    original_makeflags = os.environ.get("MAKEFLAGS")

    if sys.platform == "win32" or sys.platform == "cygwin":
        import win32api

        # Run with a Window semaphore.
        handle, env = jobserver_pool.create_sem(
            "jobserver_pool",
            jobs,
        )
        try:
            os.environ["MAKEFLAGS"] = env["MAKEFLAGS"]
            yield
        finally:
            _restore_makeflags(original_makeflags)
            win32api.CloseHandle(handle)
    else:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir_path = Path(tmpdir)
            fifo_path = tmpdir_path / "jobserver"

            read_fd = None
            write_fd = None
            try:
                read_fd, write_fd, env = jobserver_pool.create_fifo(
                    str(fifo_path), jobs
                )
                os.environ["MAKEFLAGS"] = env["MAKEFLAGS"]
                yield
            finally:
                _restore_makeflags(original_makeflags)
                if read_fd is not None:
                    os.close(read_fd)
                if write_fd is not None:
                    os.close(write_fd)
                os.remove(fifo_path)
