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
    reason="the tests create POSIX jobservers",
)

RUNNING_JOBS = 2


@pytest.fixture(autouse=True)
def makeflags_bobfile(bobfile: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule('echo "$$MAKEFLAGS" > $out').build("makeflags")
        """)
    )


@pytest.fixture(params=["fifo", "pipe"])
def running_makeflags(
    request: pytest.FixtureRequest,
    unique_tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[str]:
    if request.param == "fifo":
        read_fd, write_fd, env = jobserver_pool.create_fifo(
            str(unique_tmp_path / "fifo"), RUNNING_JOBS
        )
    else:
        read_fd, write_fd, env = jobserver_pool.create_pipe(RUNNING_JOBS)

    monkeypatch.setenv("MAKEFLAGS", env["MAKEFLAGS"])
    yield env["MAKEFLAGS"]
    os.close(read_fd)
    os.close(write_fd)


def provided_jobserver(builddir: Path, running_makeflags: str) -> bool:
    return (builddir / "makeflags").read_text() != f"{running_makeflags}\n"


@pytest.mark.parametrize(
    (
        "jobs",
        "dont_provide_jobserver",
        "ignore_existing_jobserver",
        "provides_jobserver",
    ),
    [
        pytest.param(None, False, False, False, id="default"),
        pytest.param(None, True, False, False, id="dont-provide"),
        pytest.param(None, False, True, True, id="ignore-existing"),
        pytest.param(None, True, True, False, id="ignore-existing-dont-provide"),
        pytest.param(RUNNING_JOBS, False, True, True, id="ignore-existing-jobs"),
        pytest.param(
            RUNNING_JOBS, True, True, False, id="ignore-existing-jobs-dont-provide"
        ),
    ],
)
def test_build_provides_jobserver(
    bobfile: Path,
    builddir: Path,
    running_makeflags: str,
    jobs: int | None,
    dont_provide_jobserver: bool,
    ignore_existing_jobserver: bool,
    provides_jobserver: bool,
) -> None:
    build(
        builddir,
        bobfile,
        jobs=jobs,
        dont_provide_jobserver=dont_provide_jobserver,
        ignore_existing_jobserver=ignore_existing_jobserver,
    )

    assert provided_jobserver(builddir, running_makeflags) == provides_jobserver


@pytest.mark.parametrize("dont_provide_jobserver", [False, True])
@pytest.mark.usefixtures("running_makeflags")
def test_build_jobs_with_running_jobserver_fails(
    bobfile: Path, builddir: Path, dont_provide_jobserver: bool
) -> None:
    with pytest.raises(ValueError, match="jobserver is already running"):
        build(
            builddir,
            bobfile,
            jobs=RUNNING_JOBS,
            dont_provide_jobserver=dont_provide_jobserver,
        )


@pytest.mark.parametrize("running_makeflags", ["pipe"], indirect=True)
def test_shell_inherits_running_jobserver(
    bobfile: Path, builddir: Path, running_makeflags: str
) -> None:
    read_fd, write_fd = running_makeflags.rpartition("=")[2].split(",")
    bobfile.write_text(
        dedent(f"""
            from bob.prelude import *

            shell("test -p /dev/fd/{read_fd} && test -p /dev/fd/{write_fd}")
        """)
    )

    build(builddir, bobfile)


def test_cli_uses_running_jobserver(builddir: Path, running_makeflags: str) -> None:
    subprocess.run([sys.executable, "-m", "bob", "build"], check=True, close_fds=False)

    assert not provided_jobserver(builddir, running_makeflags)
