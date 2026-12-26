import subprocess
import sys
from collections.abc import Collection
from pathlib import Path

from ninja import BIN_DIR as NINJA_BIN_DIR

from bob.core.commands.configure import configure, resolve_configs
from bob.core.constants import (
    COMPDB_PATH,
    get_build_ninja_path,
    get_compdb_ninja_path,
)


def compdb(
    builddir: Path,
    bobfile: Path,
    dont_symlink: bool,
    configs: Collection[str] = (),
    use_current_configs: bool = False,
    targets: Collection[str] = (),
    allow_build_outside_builddir: bool = False,
) -> None:
    configure(
        builddir,
        bobfile,
        resolve_configs(builddir, configs, use_current_configs),
        lazy=True,
        allow_build_outside_builddir=allow_build_outside_builddir,
    )

    build_ninja_path = get_build_ninja_path(builddir)
    returncode = subprocess.run(
        [
            Path(NINJA_BIN_DIR) / "ninja",
            "-f",
            build_ninja_path,
            "--quiet",
            "--",
            build_ninja_path,
        ],
        check=False,
    ).returncode

    if returncode != 0:
        sys.exit(returncode)

    write_compdb(builddir, dont_symlink, targets)


def write_compdb(
    builddir: Path, dont_symlink: bool, targets: Collection[str] = ()
) -> None:
    build_compdb_path = builddir / COMPDB_PATH

    ninja_args = (
        ["-t", "compdb"]
        if len(targets) == 0
        else ["-t", "compdb-targets", "--", *targets]
    )

    # Write to a separate file so that a failure keeps the previous database.
    new_compdb_path = build_compdb_path.with_name(build_compdb_path.name + ".new")
    with new_compdb_path.open("w") as f:
        returncode = subprocess.run(
            [
                Path(NINJA_BIN_DIR) / "ninja",
                "-f",
                get_compdb_ninja_path(builddir),
                *ninja_args,
            ],
            stdout=f,
            check=False,
        ).returncode

    if returncode != 0:
        new_compdb_path.unlink()
        sys.exit(returncode)

    if (
        build_compdb_path.exists()
        and build_compdb_path.read_bytes() == new_compdb_path.read_bytes()
    ):
        new_compdb_path.unlink()
    else:
        new_compdb_path.replace(build_compdb_path)

    if dont_symlink or build_compdb_path == COMPDB_PATH:
        return

    if COMPDB_PATH.exists() and not COMPDB_PATH.is_symlink():
        raise FileExistsError(
            f"Not replacing {COMPDB_PATH} with a symlink to {build_compdb_path}"
            " since it isn't one"
        )

    COMPDB_PATH.unlink(missing_ok=True)
    COMPDB_PATH.symlink_to(build_compdb_path)
