import inspect
import runpy
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from bob.core.api.scope import AttributeScope
from bob.core.constants import BOB_BUILDDIR_SUBDIRECTORY
from bob.core.context import Context


def _get_bobfile(context: Context, path: str | Path) -> Path:
    if (context.current_src_subdir / path).is_dir():
        bobfile = context.current_src_subdir / path / "Bobfile"
    else:
        bobfile = context.current_src_subdir / path

    assert bobfile.is_file(), f"Failed to find Bobfile at {path}: searched at {bobfile}"

    return bobfile


def include(path: str | Path) -> None:
    context = Context.current()
    bobfile = _get_bobfile(context, path)
    context.configure_phony_implicit_dependencies.add(bobfile)

    current = inspect.currentframe()
    assert current is not None

    caller = current.f_back
    assert caller is not None

    with AttributeScope(context, {"current_src_subdir": bobfile.parent}):
        names = runpy.run_path(str(bobfile), caller.f_globals | caller.f_locals)

    caller.f_globals.update(
        (name, value)
        for name, value in names.items()
        if not (name.startswith("__") and name.endswith("__"))
    )


# TODO: change `imports` to not be kwargs (to avoid breakages/confusion with regard to other parameters) in 0.2
def subbob(
    path: str | Path,
    configs: Mapping[str, str] | None = None,
    unique_builddir: bool = True,
    **imports: Any,
) -> dict[str, Any]:
    context = Context.current()

    bobfile = _get_bobfile(context, path)

    subbob_index = context.variables.get("subbob_index", 1)
    if not isinstance(subbob_index, int):
        raise TypeError("The variable 'subbob_index' must be an int")
    context.variables["subbob_index"] = subbob_index + 1

    changes = {
        "current_src_subdir": bobfile.parent,
        "imports": imports,
        "exports": {},
        "configs": dict(configs or {}),
    }

    if unique_builddir:
        subbob_name = f"subbob-{subbob_index}"

        if bobfile.name != "Bobfile":
            subbob_name += f"-{bobfile.stem}"
        else:
            subbob_name += f"-{bobfile.parent.name}"

        changes["current_build_subdir"] = BOB_BUILDDIR_SUBDIRECTORY / subbob_name

    with AttributeScope(
        context,
        changes,
    ):
        scopes_before = list(context.scopes)
        try:
            context.evaluate(bobfile)
        finally:
            for scope in [
                s for s in reversed(context.scopes) if s not in scopes_before
            ]:
                scope.close()
        return context.exports


def export(**exports: Any) -> None:
    context = Context.current()

    context.exports.update(exports)


def use(name: str, required: bool = True, default: Any = None) -> Any:
    context = Context.current()

    if context.imports is None:
        raise RuntimeError("Cannot `use` outside of a subbob!")

    if name in context.imports:
        return context.imports[name]

    if required:
        raise ValueError(f'Missing required import "{name}"')

    return default
