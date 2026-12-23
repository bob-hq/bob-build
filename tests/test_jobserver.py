import os
import subprocess
import sys
from collections.abc import Generator
from pathlib import Path
from textwrap import dedent

import pytest

from bob.core.commands.build import build
from bob.core.external import jobserver_pool

pytestmark = pytest.mark.skipif(
    sys.platform == "win32" or sys.platform == "cygwin",
    reason="only POSIX jobservers are used when they're already running",
)

RUNNING_JOBS = 2
RULE_COUNT = 6


@pytest.fixture(autouse=True)
def slow_bobfile(bobfile: Path) -> None:
    bobfile.write_text(
        dedent(f"""
            from bob.prelude import *

            slow = Rule(
                'echo start >> log; sleep 0.2; echo end >> log; echo "$$MAKEFLAGS" > $out',
                description="SLOW",
            )
            for i in range({RULE_COUNT}):
                slow.build(f"out-{{i}}")
        """)
    )


@pytest.fixture()
def fifo_makeflags(
    unique_tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[str]:
    read_fd, write_fd, env = jobserver_pool.create_fifo(
        str(unique_tmp_path / "fifo"), RUNNING_JOBS
    )
    monkeypatch.setenv("MAKEFLAGS", env["MAKEFLAGS"])
    yield env["MAKEFLAGS"]
    os.close(read_fd)
    os.close(write_fd)


@pytest.fixture()
def pipe_makeflags(monkeypatch: pytest.MonkeyPatch) -> Generator[str]:
    read_fd, write_fd, env = jobserver_pool.create_pipe(RUNNING_JOBS)
    monkeypatch.setenv("MAKEFLAGS", env["MAKEFLAGS"])
    yield env["MAKEFLAGS"]
    os.close(read_fd)
    os.close(write_fd)


def get_job_makeflags(builddir: Path) -> str:
    return (builddir / "out-0").read_text().removesuffix("\n")


def get_most_parallel_jobs() -> int:
    running = 0
    most = 0
    for line in Path("log").read_text().splitlines():
        running += 1 if line == "start" else -1
        most = max(most, running)
    return most


@pytest.mark.parametrize("no_pretty", [False, True])
@pytest.mark.parametrize("makeflags_fixture", ["fifo_makeflags", "pipe_makeflags"])
def test_build_uses_running_jobserver(
    request: pytest.FixtureRequest,
    bobfile: Path,
    builddir: Path,
    makeflags_fixture: str,
    no_pretty: bool,
) -> None:
    makeflags = request.getfixturevalue(makeflags_fixture)

    build(builddir, bobfile, no_pretty=no_pretty)

    assert get_job_makeflags(builddir) == makeflags
    assert get_most_parallel_jobs() == RUNNING_JOBS


def test_build_explicit_jobs_starts_jobserver(
    bobfile: Path, builddir: Path, fifo_makeflags: str
) -> None:
    build(builddir, bobfile, jobs=RUNNING_JOBS + 1)

    assert get_job_makeflags(builddir) != fifo_makeflags
    assert get_most_parallel_jobs() == RUNNING_JOBS + 1


def test_build_no_jobserver_ignores_running_jobserver(
    bobfile: Path, builddir: Path, fifo_makeflags: str
) -> None:
    build(builddir, bobfile, jobs=RUNNING_JOBS + 1, no_jobserver=True)

    assert get_job_makeflags(builddir) == fifo_makeflags
    assert get_most_parallel_jobs() == RUNNING_JOBS + 1


@pytest.mark.parametrize(
    "disabling_flag", ["--jobserver-auth=-2,-2", "--jobserver-fds=-1,-1"]
)
def test_build_disabled_jobserver_starts_jobserver(
    monkeypatch: pytest.MonkeyPatch,
    bobfile: Path,
    builddir: Path,
    fifo_makeflags: str,
    disabling_flag: str,
) -> None:
    monkeypatch.setenv("MAKEFLAGS", f"{fifo_makeflags} {disabling_flag}")

    build(builddir, bobfile)

    assert "--jobserver-auth=fifo:" in get_job_makeflags(builddir)
    assert disabling_flag not in get_job_makeflags(builddir)


def test_build_uses_last_jobserver(
    monkeypatch: pytest.MonkeyPatch, bobfile: Path, builddir: Path, fifo_makeflags: str
) -> None:
    makeflags = f" --jobserver-auth=fifo:/missing{fifo_makeflags}"
    monkeypatch.setenv("MAKEFLAGS", makeflags)

    build(builddir, bobfile)

    assert get_job_makeflags(builddir) == makeflags


def test_configure_shell_uses_running_jobserver(
    bobfile: Path, builddir: Path, pipe_makeflags: str
) -> None:
    read_fd, write_fd = pipe_makeflags.rpartition("=")[2].split(",")
    bobfile.write_text(
        dedent(f"""
            from bob.prelude import *

            shell("test -p /dev/fd/{read_fd} && test -p /dev/fd/{write_fd}")
        """)
    )

    build(builddir, bobfile)


def test_cli_uses_running_jobserver(builddir: Path, fifo_makeflags: str) -> None:
    subprocess.run([sys.executable, "-m", "bob", "build"], check=True)

    assert get_job_makeflags(builddir) == fifo_makeflags
    assert get_most_parallel_jobs() == RUNNING_JOBS
