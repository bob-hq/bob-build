import os
from pathlib import Path
from typing import Literal, overload

from bob.core.api.rule import FileTarget, RuleInput
from bob.core.api.scope import AttributeScope, Scope
from bob.core.context import Context


def build_in(path: str | Path) -> Scope:
    context = Context.current()
    return AttributeScope(
        context, {"current_build_subdir": context.current_build_subdir / path}
    )


def src_in(path: str | Path) -> Scope:
    context = Context.current()
    return AttributeScope(
        context, {"current_src_subdir": context.current_src_subdir / path}
    )


def builddir() -> Path:
    context = Context.current()
    return context.builddir / context.current_build_subdir


def srcdir() -> Path:
    context = Context.current()
    return context.current_src_subdir


def rootdir() -> Path:
    return Path(os.path.relpath(".", srcdir()))


@overload
def read(path: RuleInput.Type, text: Literal[False] = False) -> bytes: ...
@overload
def read(path: RuleInput.Type, text: Literal[True]) -> str: ...


def read(path: RuleInput.Type, text: bool = False) -> str | bytes:
    resolved_path = RuleInput.resolve(path, path_only=True)

    context = Context.current()
    if isinstance(path, FileTarget):
        context.configure_implicit_dependencies.add(path)
    else:
        context.configure_phony_implicit_dependencies.add(resolved_path)

    if text:
        return resolved_path.read_text()

    return resolved_path.read_bytes()


def glob(pattern: str, path: str | Path | None = None) -> list[Path]:
    context = Context.current()

    if path is None:
        path = Path(".")

    src = srcdir()
    path = src / path

    assert path.is_dir(), "The path to glob must be a directory!"

    builddir = context.builddir.resolve()
    sources = {path} | {
        p
        for p in path.rglob("*")
        if path.resolve().is_relative_to(builddir)
        or not p.resolve().is_relative_to(builddir)
    }

    context.configure_phony_implicit_dependencies.update(
        p for p in sources if p.is_dir()
    )

    return sorted(
        [Path(p.relative_to(src)) for p in path.glob(pattern) if p in sources],
        key=lambda p: str(p),
    )
