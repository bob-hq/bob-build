from collections.abc import Generator
from pathlib import Path
from types import MappingProxyType

import pytest

from bob.core.api.path import glob
from bob.core.api.rule import FileTarget, Rule
from bob.core.api.scoped_value import ScopedValue
from bob.core.api.variable import Variable
from bob.core.context import Context


@pytest.fixture()
def context(unique_tmp_path: Path, builddir: Path) -> Generator[Context]:
    with Context(builddir, Path("Bobfile"), {}, False) as context:
        yield context


def test_rule_unused_variable_in_constructor(context: Context) -> None:
    with pytest.raises(KeyError, match="dummy"):
        Rule("echo hi > $out", variables={"dummy": "hi"})


def test_rule_unused_variable_in_build(context: Context) -> None:
    rule: Rule[FileTarget] = Rule("echo hi > $out")
    with pytest.raises(KeyError, match="dummy"):
        rule.build("hi", variables={"dummy": "hi"})


def test_rule_uninitialized_variable(context: Context) -> None:
    rule: Rule[FileTarget] = Rule("echo $something > $out")
    with pytest.raises(ValueError, match='Variable "something" is uninitialized'):
        rule.build("hi")


def test_glob(unique_tmp_path: Path, context: Context) -> None:
    for f in (
        unique_tmp_path / "dummy" / "inside" / "a.txt",
        unique_tmp_path / "another" / "fun.txt",
        unique_tmp_path / "outside.txt",
        unique_tmp_path / "dummy" / "a.c",
    ):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"")

    assert glob("**/*.txt", "dummy") == [Path("dummy/inside/a.txt")]
    assert glob("**/*.c") == [Path("dummy/a.c")]


def test_rule_rejects_string_inputs(context: Context) -> None:
    rule: Rule[FileTarget] = Rule("cp $in $out")
    with pytest.raises(
        TypeError, match="`inputs` must be a list, not a string: 'main.c'"
    ):
        rule.build("out", inputs="main.c")


def test_rule_accepts_tuples_and_mappings(context: Context) -> None:
    rule: Rule[FileTarget] = Rule("cat $in $extra > $out", implicit=("b.txt",))

    assert rule.implicit.get() == ["b.txt"]
    assert rule.build(
        "out",
        inputs=("a.txt",),
        variables=MappingProxyType({"extra": ("b.txt",)}),
    ) == FileTarget(Path("build/out"))


def test_rule_return_all_outputs(context: Context) -> None:
    rule: Rule[FileTarget] = Rule(
        "touch $out $out.implicit extra", implicit_outputs=["$out.implicit"]
    )

    assert rule.build("out", implicit_outputs=["extra"], return_all_outputs=True) == (
        [FileTarget(Path("build/out"))],
        [FileTarget(Path("build/extra")), FileTarget(Path("build/out.implicit"))],
    )


def test_scoped_value_add_list(context: Context) -> None:
    value = ScopedValue[list[str]](["a"])

    with value.add(["b"]):
        assert value.get() == ["a", "b"]

    assert value.get() == ["a"]


def test_rule_invalid_dollar(context: Context) -> None:
    with pytest.raises(ValueError, match=r"Invalid command: 'echo \$ > \$out'"):
        Rule("echo $ > $out")


def test_rule_variable_names_like_ninja(context: Context) -> None:
    rule: Rule[FileTarget] = Rule("echo hi > $out-tmp")
    with pytest.raises(ValueError, match='Variable "out-tmp" is uninitialized'):
        rule.build("out")


def test_variable_add_to_several_rules(context: Context) -> None:
    first: Rule[FileTarget] = Rule("echo $flags > $out", variables={"flags": ["a"]})
    second: Rule[FileTarget] = Rule("echo $flags > $out", variables={"flags": ["b"]})

    with Variable("flags", first, second).add(["v"]):
        assert first["flags"].get() == ["a", "v"]
        assert second["flags"].get() == ["b", "v"]


def test_rule_without_outputs(context: Context) -> None:
    rule: Rule[list[FileTarget]] = Rule("true", single_output=False)
    with pytest.raises(ValueError, match="Expected at least one output!"):
        rule.build()


def test_rule_rejects_pipe_in_path(context: Context) -> None:
    rule: Rule[FileTarget] = Rule("cp $in $out")
    with pytest.raises(ValueError, match=r"Ninja can't express the path 'build/a\|b'"):
        rule.build("a|b", inputs=["in"])
    with pytest.raises(ValueError, match=r"Ninja can't express the path 'c\|d'"):
        rule.build("out", inputs=["c|d"])
