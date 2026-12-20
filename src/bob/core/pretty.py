import math
import os
import subprocess
import sys
from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from typing import IO

from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)
from rich.text import Text

from bob.core.constants import BOB_BUILDDIR_SUBDIRECTORY
from bob.core.log import console

PRETTY_SEPARATOR = " BOB_NINJA_SEPARATOR "
DESCRIPTION_WIDTH = 10

PRETTY_COLORS = (
    "yellow",
    "blue",
    "green",
    "magenta",
    "cyan",
    "bright_yellow",
    "bright_blue",
    "bright_green",
    "bright_magenta",
    "bright_cyan",
)


NINJA_OUTPUT_NONPARSED_BLACKLIST = {"ninja: Jobserver mode detected"}
NINJA_OUTPUT_PARSED_BLACKLIST = {
    f"/{BOB_BUILDDIR_SUBDIRECTORY}/bob-shell-output-",
}


def truncate_middle(text: str, width: int) -> str:
    ELLIPSIS = "..."

    if len(text) <= width:
        return text

    if width <= len(ELLIPSIS):
        return text[: max(width, 0)]

    width -= len(ELLIPSIS)
    return text[: width // 2] + ELLIPSIS + text[-math.ceil(width / 2) :]


@contextmanager
def pretty_configuring() -> Generator[Callable[[], AbstractContextManager[None]]]:
    with Progress(
        SpinnerColumn(),
        TimeElapsedColumn(),
        TextColumn("Configuring..."),
        BarColumn(bar_width=None),
        console=console,
        transient=True,
    ) as progress:
        progress.add_task("", total=None)

        @contextmanager
        def paused() -> Generator[None]:
            progress.stop()
            try:
                yield
            finally:
                progress.start()

        yield paused


def pretty_run_ninja(arguments: list[os.PathLike[str] | str]) -> int:
    env = os.environ.copy()
    env["NINJA_STATUS"] = f"%f,%t{PRETTY_SEPARATOR}"
    env["CLICOLOR_FORCE"] = "1"

    p = subprocess.Popen(
        arguments, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env
    )
    assert p.stdout is not None
    stdout: IO[bytes] = p.stdout

    with Progress(
        SpinnerColumn(),
        MofNCompleteColumn(),
        BarColumn(bar_width=None),
        TaskProgressColumn(),
        TimeRemainingColumn(),
        console=console,
        transient=True,
    ) as progress:
        task_id = progress.add_task("", total=None)
        while line := stdout.readline():
            try:
                decoded = line.decode().removeprefix("\n").removesuffix("\n")
            except UnicodeDecodeError:
                sys.stdout.buffer.write(line)
                continue

            if any(b in decoded for b in NINJA_OUTPUT_NONPARSED_BLACKLIST):
                continue

            try:
                parameters, _, command = decoded.strip().partition(PRETTY_SEPARATOR)
                finished_edges, total_edges = [int(x) for x in parameters.split(",")]
            except ValueError:
                console.print(decoded, highlight=False, markup=False)
                continue

            progress.update(
                task_id,
                completed=finished_edges,
                total=total_edges,
            )

            if any(b in decoded for b in NINJA_OUTPUT_PARSED_BLACKLIST):
                continue

            description, _, outputs = command.partition(" ")

            color = PRETTY_COLORS[ord(description[0]) % len(PRETTY_COLORS)]

            outputs = truncate_middle(" " + outputs, console.width - DESCRIPTION_WIDTH)

            console.print(
                Text(description.ljust(DESCRIPTION_WIDTH), style=color)
                + Text(outputs, style="white"),
                highlight=False,
                markup=False,
            )

    return p.wait()
