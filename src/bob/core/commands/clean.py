import json
import shutil
from logging import getLogger
from pathlib import Path

from bob.core.constants import (
    BOB_BUILDDIR_SUBDIRECTORY,
    COMPDB_PATH,
    get_arguments_path,
)


def clean(builddir: Path, force: bool = False) -> None:
    if not builddir.exists():
        return

    if not force and not (builddir / BOB_BUILDDIR_SUBDIRECTORY).exists():
        getLogger(__name__).warning(
            f"Not deleting {builddir} since it doesn't seem to be a Bob build directory!"
        )
        return

    project_paths = [Path.cwd()]
    arguments_path = get_arguments_path(builddir)
    if arguments_path.exists():
        project_paths.append(Path(json.loads(arguments_path.read_text())["bobfile"]))

    for path in project_paths:
        if path.resolve().is_relative_to(builddir.resolve()):
            raise ValueError(f"Refusing to delete {builddir} since it contains {path}")

    if (
        COMPDB_PATH.is_symlink()
        and Path(builddir).resolve() == COMPDB_PATH.resolve().parent
    ):
        COMPDB_PATH.unlink(missing_ok=True)

    shutil.rmtree(builddir)
