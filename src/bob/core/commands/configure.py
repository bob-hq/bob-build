import json
from collections.abc import Callable, Collection
from contextlib import AbstractContextManager, ExitStack, nullcontext
from pathlib import Path
from typing import cast

from bob.core.constants import get_arguments_path, get_build_ninja_path
from bob.core.context import Context
from bob.core.pretty import pretty_configuring


def configure(
    builddir: Path,
    bobfile: Path,
    configs: Collection[str] = (),
    use_current_configs: bool = False,
    lazy: bool = False,
    allow_build_outside_builddir: bool = False,
    from_ninja: bool = False,
) -> None:
    arguments_path = get_arguments_path(builddir)

    resolved_configs: dict[str, str] = {}
    if use_current_configs:
        assert len(configs) == 0, "Can't provide configs and use current configs!"
        with open(arguments_path, "r") as f:
            resolved_configs = cast(dict[str, str], json.load(f)["configs"])
    else:
        for config in configs:
            key, separator, value = config.partition("=")
            if separator == "":
                raise ValueError(f'Invalid config "{config}", expected KEY=VALUE')
            resolved_configs[key] = value

    serialized_arguments = json.dumps(
        {
            "bobfile": str(bobfile),
            "allow_build_outside_builddir": allow_build_outside_builddir,
            "configs": resolved_configs,
        },
        indent=4,
        sort_keys=True,
    )
    arguments_changed = not (
        arguments_path.exists() and arguments_path.read_text() == serialized_arguments
    )
    if arguments_changed:
        arguments_path.parent.mkdir(parents=True, exist_ok=True)
        arguments_path.write_text(serialized_arguments)

    if lazy and not arguments_changed and get_build_ninja_path(builddir).exists():
        return

    with ExitStack() as stack:
        console: Callable[[], AbstractContextManager[None]] = (
            nullcontext if from_ninja else stack.enter_context(pretty_configuring())
        )
        context = stack.enter_context(
            Context(
                builddir,
                bobfile,
                resolved_configs,
                allow_build_outside_builddir,
                console=console,
            )
        )
        context.evaluate(bobfile, restore_configs=False)
