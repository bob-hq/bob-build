import io
import math
import os
import subprocess
import sys
from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from typing import cast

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

PRETTY_PREFIX = b"\x02BOB_NINJA_STATUS "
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


NINJA_OUTPUT_NONPARSED_BLACKLIST = {b"ninja: Jobserver mode detected"}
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
    env["NINJA_STATUS"] = f"{PRETTY_PREFIX.decode()}%f,%t{PRETTY_SEPARATOR}"
    env["CLICOLOR_FORCE"] = "1"

    p = subprocess.Popen(
        arguments,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env,
        close_fds=False,
    )
    assert p.stdout is not None
    stdout = cast("io.BufferedReader[io.FileIO]", p.stdout)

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
        line_start = b""
        while byte := stdout.read(1):
            line_start += byte

            if line_start in NINJA_OUTPUT_NONPARSED_BLACKLIST:
                stdout.readline()
                line_start = b""
                continue

            if line_start == PRETTY_PREFIX:
                line_start = b""
                line = stdout.readline()
                progress.live.start(refresh=True)

                try:
                    decoded = line.decode().removesuffix("\n")
                except UnicodeDecodeError:
                    sys.stdout.buffer.write(line)
                    continue

                try:
                    parameters, _, command = decoded.strip().partition(PRETTY_SEPARATOR)
                    finished_edges, total_edges = [
                        int(x) for x in parameters.split(",")
                    ]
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

                outputs = truncate_middle(
                    " " + outputs, console.width - DESCRIPTION_WIDTH
                )

                console.print(
                    Text(description.ljust(DESCRIPTION_WIDTH), style=color)
                    + Text(outputs, style="white"),
                    highlight=False,
                    markup=False,
                )
                continue

            held_prefixes = (PRETTY_PREFIX, *NINJA_OUTPUT_NONPARSED_BLACKLIST)
            if any(prefix.startswith(line_start) for prefix in held_prefixes):
                continue

            progress.live.stop()
            chunk = line_start
            line_start = b""
            while True:
                sys.stdout.buffer.write(chunk)
                sys.stdout.buffer.flush()
                if chunk.endswith(b"\n"):
                    break

                available = stdout.peek()
                if not available:
                    break

                newline_index = available.find(b"\n")
                if newline_index == -1:
                    chunk = stdout.read(len(available))
                else:
                    chunk = stdout.read(newline_index + 1)

        sys.stdout.buffer.write(line_start)

    return p.wait()
