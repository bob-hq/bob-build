import json
from pathlib import Path
from textwrap import dedent

import pytest

from bob.core.commands.build import build
from bob.core.commands.clean import clean
from bob.core.commands.compdb import compdb
from bob.core.constants import get_build_ninja_path
from tests.utilities import (
    assert_modification_time_does_not_change,
    assert_modification_time_increases,
)


def test_build_lazy_glob(unique_tmp_path: Path, bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            glob("**/*.c", "dummy")
        """)
    )

    for f in (
        unique_tmp_path / "dummy" / "inside" / "a.txt",
        unique_tmp_path / "another" / "fun.txt",
        unique_tmp_path / "outside.txt",
        unique_tmp_path / "dummy" / "a.c",
    ):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"")

    build(builddir, bobfile)

    with (
        assert_modification_time_does_not_change(get_build_ninja_path(builddir)),
    ):
        build(builddir, bobfile)

    (unique_tmp_path / "dummy" / "inside" / "sheesh.c").write_bytes(b"")

    with (
        assert_modification_time_increases(get_build_ninja_path(builddir)),
    ):
        build(builddir, bobfile)


def test_build_always(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *
            
            Rule("echo hi > $out", always=True).build("hi")
    """)
    )

    build(builddir, bobfile)
    assert (builddir / "hi").read_text() == "hi\n"

    with (
        assert_modification_time_increases(builddir / "hi"),
    ):
        build(builddir, bobfile)
        assert (builddir / "hi").read_text() == "hi\n"


def test_build_shell_output_rule(
    unique_tmp_path: Path, bobfile: Path, builddir: Path
) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *
            
            built_magic = shell_output_rule("cat magic").build("magic")
            Rule("cp $in $out").build("copied_magic", inputs=[built_magic])
    """)
    )

    magic_path = unique_tmp_path / "magic"
    magic_path.write_text("initial magic")

    built_magic_path = builddir / "magic"
    copied_magic_path = builddir / "copied_magic"

    build(builddir, bobfile)
    assert (
        built_magic_path.read_text() == copied_magic_path.read_text() == "initial magic"
    )

    with (
        assert_modification_time_does_not_change(built_magic_path),
        assert_modification_time_does_not_change(copied_magic_path),
    ):
        build(builddir, bobfile)
        assert (
            built_magic_path.read_text()
            == copied_magic_path.read_text()
            == "initial magic"
        )

    magic_path.write_text("modified magic")

    with (
        assert_modification_time_increases(built_magic_path),
        assert_modification_time_increases(copied_magic_path),
    ):
        build(builddir, bobfile)
        assert (
            built_magic_path.read_text()
            == copied_magic_path.read_text()
            == "modified magic"
        )


def test_build_shell(unique_tmp_path: Path, bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *
            
            output = shell("cat magic")
            Rule(f"echo {output} > $out").build("magic")
    """)
    )

    magic_path = unique_tmp_path / "magic"
    magic_path.write_text("initial magic")

    built_magic_path = builddir / "magic"

    build(builddir, bobfile)
    assert built_magic_path.read_text() == "initial magic\n"

    with (
        assert_modification_time_does_not_change(built_magic_path),
        assert_modification_time_does_not_change(get_build_ninja_path(builddir)),
    ):
        build(builddir, bobfile)
        assert built_magic_path.read_text() == "initial magic\n"

    magic_path.write_text("modified magic")

    with (
        assert_modification_time_increases(built_magic_path),
        assert_modification_time_increases(get_build_ninja_path(builddir)),
    ):
        build(builddir, bobfile)
        assert built_magic_path.read_text() == "modified magic\n"


def test_build_runs_shell_once(
    unique_tmp_path: Path, bobfile: Path, builddir: Path
) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            shell("echo run >> runs")
    """)
    )

    runs_path = unique_tmp_path / "runs"

    build(builddir, bobfile)
    runs_before = runs_path.read_text().count("run")

    build(builddir, bobfile)
    assert runs_path.read_text().count("run") == runs_before + 1


def test_build_glob_doesnt_break_after_deleted_folders(
    unique_tmp_path: Path, bobfile: Path, builddir: Path
) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *
            
            glob("**/*.txt", "src")
    """)
    )

    dummy_path = unique_tmp_path / "src" / "dummy"
    dummy_path.mkdir(parents=True)

    build(builddir, bobfile)
    assert get_build_ninja_path(builddir).is_file()

    dummy_path.rmdir()

    with (
        assert_modification_time_increases(get_build_ninja_path(builddir)),
    ):
        build(builddir, bobfile)


def test_build_quotes_single_path_variable(
    unique_tmp_path: Path, bobfile: Path, builddir: Path
) -> None:
    bobfile.write_text(
        dedent("""
            from pathlib import Path

            from bob.prelude import *

            Rule("cat $source > $out", description="CAT").build(
                "copied.txt", variables={"source": Path("with space.txt")}
            )
        """)
    )
    (unique_tmp_path / "with space.txt").write_text("contents\n")

    build(builddir, bobfile)

    assert (builddir / "copied.txt").read_text() == "contents\n"


@pytest.mark.parametrize(("jobs", "no_provided_jobserver"), [(0, False), (2, True)])
def test_build_jobs(
    bobfile: Path, builddir: Path, jobs: int, no_provided_jobserver: bool
) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule("echo hi > $out").build("hi")
        """)
    )

    build(builddir, bobfile, jobs=jobs, no_provided_jobserver=no_provided_jobserver)

    assert (builddir / "hi").read_text() == "hi\n"


def test_build_unchecked_failing_shell(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            shell("echo hi; exit 1", check=False)
        """)
    )

    build(builddir, bobfile)

    with assert_modification_time_does_not_change(get_build_ninja_path(builddir)):
        build(builddir, bobfile)


def test_build_failing_shell_output_rule(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            shell_output_rule("exit 1", check=True).build("out")
        """)
    )

    with pytest.raises(SystemExit):
        build(builddir, bobfile)

    assert not (builddir / "out").exists()


def test_build_input_starting_with_dollar(builddir: Path) -> None:
    bobfile = Path("Bobfile")
    Path("$HOME").write_text("hi\n")
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule("cp $in $out").build("out", inputs=["$HOME"])
        """)
    )

    build(builddir, bobfile)

    assert (builddir / "out").read_text() == "hi\n"


def test_build_shows_failing_shell(
    unique_tmp_path: Path,
    bobfile: Path,
    builddir: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            shell("[ -f flag ] && exit 1 || true")
        """)
    )

    build(builddir, bobfile)
    (unique_tmp_path / "flag").touch()
    capsys.readouterr()

    with pytest.raises(SystemExit):
        build(builddir, bobfile)

    assert "exited with return code" in capsys.readouterr().out


def test_build_target_starting_with_dash(bobfile: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            shell_output_rule("echo hi").build("-out")
        """)
    )

    build(Path("."), bobfile, targets=["-out"])

    assert Path("-out").read_text() == "hi\n"


def test_build_deduplicates_normalized_dependencies(
    unique_tmp_path: Path, bobfile: Path, builddir: Path
) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            glob("*", "a")
            glob("*", "b/../a")
            glob("*", "./a/")
            read("Bobfile")
            read("b/../Bobfile")
        """)
    )

    (unique_tmp_path / "a").mkdir()
    (unique_tmp_path / "b").mkdir()

    build(builddir, bobfile)


def test_build_another_bobfile(
    unique_tmp_path: Path, bobfile: Path, builddir: Path
) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule("echo one > $out").build("one")
        """)
    )
    another_bobfile = unique_tmp_path / "Another"
    another_bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule("echo two > $out").build("two")
        """)
    )

    build(builddir, bobfile)
    build(builddir, another_bobfile)

    assert (builddir / "two").read_text() == "two\n"


def test_build_allow_build_outside_builddir_after_build(
    bobfile: Path, builddir: Path
) -> None:
    contents = dedent("""
        from bob.prelude import *

        Rule("echo hi > $out").build("inside")
    """)
    bobfile.write_text(contents)

    build(builddir, bobfile)

    bobfile.write_text(contents.replace('"inside"', '"../outside"'))
    build(builddir, bobfile, allow_build_outside_builddir=True)

    assert Path("outside").read_text() == "hi\n"


def test_build_reconfigures_after_unclosed_build_in(
    bobfile: Path, builddir: Path
) -> None:
    contents = dedent("""
        from bob.prelude import *

        build_in("out")
        Rule("echo one > $out").build("message")
    """)
    bobfile.write_text(contents)

    build(builddir, bobfile)

    bobfile.write_text(contents.replace("one", "two"))
    build(builddir, bobfile)

    assert (builddir / "out" / "message").read_text() == "two\n"


def test_build_keeps_rule_variables_after_subbob(
    unique_tmp_path: Path, bobfile: Path, builddir: Path
) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            subbob("sub")["echo"].build("message")
        """)
    )
    (unique_tmp_path / "sub").mkdir()
    (unique_tmp_path / "sub" / "Bobfile").write_text(
        dedent("""
            from bob.prelude import *

            export(echo=Rule("echo $message > $out", variables={"message": "hi"}))
        """)
    )

    build(builddir, bobfile)

    assert (builddir / "message").read_text() == "hi\n"


def test_compdb_reconfigures(
    unique_tmp_path: Path, bobfile: Path, builddir: Path
) -> None:
    contents = dedent("""
        from bob.prelude import *

        Rule("cp $in $out", compile_command="cc -c $in").build("a.o", inputs=["a.c"])
    """)
    bobfile.write_text(contents)
    (unique_tmp_path / "a.c").touch()

    compdb(builddir, bobfile, dont_symlink=True)

    bobfile.write_text(contents.replace("a.", "b."))
    compdb(builddir, bobfile, dont_symlink=True)

    assert [
        entry["file"]
        for entry in json.loads((builddir / "compile_commands.json").read_text())
        if entry["command"]
    ] == [str(unique_tmp_path / "b.c")]


def test_build_builddir_with_dollar(bobfile: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule("echo hi > $out").build("hi")
        """)
    )
    builddir = Path("build$dollar")

    build(builddir, bobfile)

    assert (builddir / "bob" / ".ninja_log").exists()


def test_build_clean_with_current_configs(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule("echo $message > $out").build(
                "message", variables={"message": config("MESSAGE", required=True)}
            )
        """)
    )

    build(builddir, bobfile, configs=["MESSAGE=hi"])
    build(builddir, bobfile, do_clean=True, use_current_configs=True)

    assert (builddir / "message").read_text() == "hi\n"


def test_compdb_in_current_directory(bobfile: Path) -> None:
    bobfile.write_text("")

    compdb(Path("."), bobfile, dont_symlink=False)

    assert [
        entry
        for entry in json.loads(Path("compile_commands.json").read_text())
        if entry["command"]
    ] == []


def test_build_in_newline(unique_tmp_path: Path, bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule(
                "cat $rspfile > $out", rspfile="$out.rsp", rspfile_content="$in_newline"
            ).build("inputs", inputs=["a", "b"])
        """)
    )
    (unique_tmp_path / "a").touch()
    (unique_tmp_path / "b").touch()

    build(builddir, bobfile)

    assert (builddir / "inputs").read_text() == (
        f"{unique_tmp_path / 'a'}\n{unique_tmp_path / 'b'}"
    )


def test_build_rspfile_variable(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule(
                "cat $rspfile > $out", rspfile="$out.$suffix", rspfile_content="hi"
            ).build("out", variables={"suffix": "rsp"})
        """)
    )

    build(builddir, bobfile)

    assert (builddir / "out").read_text() == "hi"


def test_build_depfile_variable(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule("echo $out: > $depfile && touch $out", depfile="$out.d").build("out")
        """)
    )

    build(builddir, bobfile)

    assert (builddir / "out").exists()


def test_clean_refuses_builddir_containing_current_directory(bobfile: Path) -> None:
    bobfile.write_text("")
    build(Path("."), bobfile)

    with pytest.raises(ValueError, match="Refusing to delete"):
        clean(Path("."))

    assert bobfile.exists()


def test_clean_refuses_builddir_containing_bobfile(unique_tmp_path: Path) -> None:
    bobfile = unique_tmp_path / "project" / "Bobfile"
    bobfile.parent.mkdir()
    bobfile.write_text("")
    build(bobfile.parent, bobfile)

    with pytest.raises(ValueError, match="Refusing to delete"):
        clean(bobfile.parent)

    assert bobfile.exists()


def test_build_glob_ignores_builddir(
    unique_tmp_path: Path, bobfile: Path, builddir: Path
) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            for source in glob("**/*.c"):
                Rule("cp $in $out").build(source, inputs=[source])
        """)
    )
    (unique_tmp_path / "a.c").write_text("int a;\n")

    build(builddir, bobfile)

    with assert_modification_time_does_not_change(get_build_ninja_path(builddir)):
        build(builddir, bobfile)

    assert not (builddir / "build").exists()


def test_build_reads_built_file(bobfile: Path, builddir: Path) -> None:
    contents = dedent("""
        from bob.prelude import *

        generated = Rule("echo hi > $out").build("generated")
        if generated.path.exists():
            Rule("echo $message > $out").build(
                "message", variables={"message": read(generated, text=True).strip()}
            )
    """)
    bobfile.write_text(contents)

    build(builddir, bobfile)

    bobfile.write_text(contents + "\n")
    build(builddir, bobfile)

    assert (builddir / "message").read_text() == "hi\n"


def test_compdb_keeps_existing_file(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text("")
    Path("compile_commands.json").write_text("[]")

    with pytest.raises(FileExistsError, match="compile_commands.json"):
        compdb(builddir, bobfile, dont_symlink=False)

    assert not Path("compile_commands.json").is_symlink()


def test_build_resolves_rule_paths_like_build_paths(
    unique_tmp_path: Path, bobfile: Path, builddir: Path
) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            subbob("sub")
        """)
    )
    (unique_tmp_path / "sub").mkdir()
    (unique_tmp_path / "sub" / "Bobfile").write_text(
        dedent("""
            from bob.prelude import *

            Rule(
                "cat $in > $out && touch $out.extra",
                implicit=["implicit.txt", "dollar$$sign.txt"],
                order_only=["order-only.txt"],
                implicit_outputs=["out.extra"],
            ).build("out", inputs=["in.txt"])
        """)
    )
    for name in ("in.txt", "implicit.txt", "dollar$sign.txt", "order-only.txt"):
        (unique_tmp_path / "sub" / name).touch()

    build(builddir, bobfile)

    assert (builddir / "bob" / "subbob-1-sub" / "out.extra").exists()


def test_build_with_caught_shell_failure(
    unique_tmp_path: Path, bobfile: Path, builddir: Path
) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            try:
                shell("test -f flag")
                state = "present"
            except ValueError:
                state = "missing"
            Rule("echo $state > $out").build("state", variables={"state": state})
        """)
    )

    build(builddir, bobfile)
    build(builddir, bobfile)

    assert (builddir / "state").read_text() == "missing\n"

    (unique_tmp_path / "flag").touch()
    build(builddir, bobfile)

    assert (builddir / "state").read_text() == "present\n"


def test_build_shell_command_with_comment(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            assert shell("echo hi # comment") == "hi\\n"
        """)
    )

    build(builddir, bobfile)

    with assert_modification_time_does_not_change(get_build_ninja_path(builddir)):
        build(builddir, bobfile)


def test_build_keeps_unchanged_compdb(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule("touch $out", compile_command="cc -c $in").build("a.o", inputs=["a.c"])
        """)
    )
    Path("a.c").touch()
    build(builddir, bobfile)

    with assert_modification_time_does_not_change(builddir / "compile_commands.json"):
        build(builddir, bobfile)


def test_build_recovers_from_invalid_ninja_file(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule("echo one > $out").build("same")
            Rule("echo two > $out").build("same")
        """)
    )

    with pytest.raises(ValueError, match="multiple rules generate build/same"):
        build(builddir, bobfile)

    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule("echo one > $out").build("same")
        """)
    )
    build(builddir, bobfile)

    assert (builddir / "same").read_text() == "one\n"
