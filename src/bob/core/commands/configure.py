import json
from collections.abc import Callable, Collection
from contextlib import AbstractContextManager, ExitStack, nullcontext
from pathlib import Path
from typing import cast

from bob.core.constants import get_build_ninja_path, get_configs_path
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
    configs_path = get_configs_path(builddir)

    resolved_configs: dict[str, str] = {}
    if use_current_configs:
        assert len(configs) == 0, "Can't provide configs and use current configs!"
        with open(configs_path, "r") as f:
            resolved_configs = cast(dict[str, str], json.load(f))
    else:
        for config in configs:
            key, separator, value = config.partition("=")
            if separator == "":
                raise ValueError(f'Invalid config "{config}", expected KEY=VALUE')
            resolved_configs[key] = value

        serialized_configs = json.dumps(resolved_configs, indent=4, sort_keys=True)
        if not (
            configs_path.exists() and configs_path.read_text() == serialized_configs
        ):
            configs_path.parent.mkdir(parents=True, exist_ok=True)
            configs_path.write_text(serialized_configs)

    if lazy and get_build_ninja_path(builddir).exists():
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
