import os
import subprocess
import sys
from collections.abc import Collection, Iterable
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path

import rich_click as click
from ninja import BIN_DIR as NINJA_BIN_DIR

from bob.core.commands.clean import clean
from bob.core.commands.compdb import compdb
from bob.core.commands.configure import configure
from bob.core.constants import get_build_ninja_path
from bob.core.jobserver import has_usable_jobserver, jobserver
from bob.core.pretty import pretty_run_ninja


def run_ninja(
    builddir: Path,
    targets: Iterable[os.PathLike[str] | str] = (),
    no_pretty: bool = False,
    extra_ninja_arguments: list[str] | None = None,
) -> None:
    arguments: list[os.PathLike[str] | str] = [
        Path(NINJA_BIN_DIR) / "ninja",
        "-f",
        str(get_build_ninja_path(builddir)),
    ]

    if extra_ninja_arguments is not None:
        arguments.extend(extra_ninja_arguments)

    arguments.extend(["--", *targets])

    returncode = (
        subprocess.run(arguments, check=False, close_fds=False).returncode
        if no_pretty
        else pretty_run_ninja(arguments)
    )

    if returncode != 0:
        sys.exit(returncode)


def build(
    builddir: Path,
    bobfile: Path,
    do_clean: bool = False,
    no_compdb: bool = False,
    symlink_compdb: bool = False,
    configs: Collection[str] = (),
    use_current_configs: bool = False,
    targets: Collection[str] = (),
    jobs: int | None = None,
    no_jobserver: bool = False,
    ignore_invalid_jobserver: bool = False,
    ignore_existing_jobserver: bool = False,
    no_pretty: bool = False,
    allow_build_outside_builddir: bool = False,
    extra_ninja_arguments: list[str] | None = None,
) -> None:
    use_running_jobserver = (
        not no_jobserver
        and not ignore_existing_jobserver
        and has_usable_jobserver(ignore_invalid_jobserver)
    )
    if use_running_jobserver and jobs is not None:
        raise click.ClickException(
            f"Expected no `-j` since a jobserver is already running, but got `-j {jobs}`."
            " Remove it to use the running jobserver, or use"
            " `--ignore-existing-jobserver` to ignore that one."
        )

    if jobs is None:
        jobs = os.cpu_count() or 1

    context: AbstractContextManager[None] = nullcontext()

    if no_jobserver or jobs == 0:
        extra_ninja_arguments = [f"-j{jobs}", *(extra_ninja_arguments or [])]
    elif not use_running_jobserver:
        context = jobserver(jobs)

    with context:
        if do_clean:
            clean(builddir)

        configure(
            builddir,
            bobfile,
            configs,
            use_current_configs,
            lazy=True,
            allow_build_outside_builddir=allow_build_outside_builddir,
        )

        try:
            run_ninja(builddir, targets, no_pretty, extra_ninja_arguments)
        finally:
            if not no_compdb and get_build_ninja_path(builddir).exists():
                compdb(
                    builddir,
                    bobfile,
                    dont_symlink=not symlink_compdb,
                    use_current_configs=True,
                    targets=targets,
                )
