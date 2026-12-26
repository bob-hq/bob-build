import re
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

import pytest

from bob.core.commands.configure import configure, resolve_configs
from bob.core.constants import get_build_ninja_path
from tests.utilities import ROOT, assert_modification_time_does_not_change

CASES_PATH = ROOT / "tests" / "cases"
PYTHON_PATHS = rf" (?:{re.escape(sys.prefix)}|{re.escape(sys.base_prefix)})/[^\s:]+\.py"


@pytest.mark.parametrize(
    "case", [case.stem for case in CASES_PATH.iterdir() if case.suffix == ".bob"]
)
def test_configure(pytestconfig: pytest.Config, case: str, builddir: Path) -> None:
    bobfile = (CASES_PATH / f"{case}.bob").resolve()
    expected_ninja_path = CASES_PATH / f"{case}.ninja"

    subprocess.run(
        [sys.executable, "-m", "bob", "configure", "-f", bobfile, "-B", builddir],
        check=True,
    )

    build_ninja_path = get_build_ninja_path(builddir)

    actual = re.sub(PYTHON_PATHS, "", build_ninja_path.read_text())
    actual = actual.replace(str(ROOT), "$root")

    if pytestconfig.getoption("--update"):
        expected_ninja_path.write_text(actual)
    else:
        expected = expected_ninja_path.read_text()
        assert actual == expected


def test_ninja_removed_when_configure_fails(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule("echo hi > $out", description="ECHO").build("hi")
            raise RuntimeError("configure exception")
        """)
    )

    with pytest.raises(RuntimeError, match="configure exception"):
        configure(builddir, bobfile)

    assert not get_build_ninja_path(builddir).exists()


def test_configure_lazy(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            Rule("echo hi > $out", description="ECHO").build("hi")
        """)
    )

    configure(builddir, bobfile, lazy=True)
    assert get_build_ninja_path(builddir).is_file()

    with (
        assert_modification_time_does_not_change(get_build_ninja_path(builddir)),
    ):
        configure(builddir, bobfile, lazy=True)


def test_configure_rejects_config_without_value(builddir: Path) -> None:
    with pytest.raises(ValueError, match='Invalid config "KEY", expected KEY=VALUE'):
        resolve_configs(builddir, ["KEY"])


def test_configure_error_traceback(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text('raise RuntimeError("configure exception")\n')

    result = subprocess.run(
        [sys.executable, "-m", "bob", "configure", "-f", bobfile, "-B", builddir],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "configure exception" in result.stdout
    assert "Error in sys.excepthook" not in result.stderr


def test_configure_include_keeps_file(
    unique_tmp_path: Path, bobfile: Path, builddir: Path
) -> None:
    bobfile.write_text(
        dedent("""
            from pathlib import Path

            from bob.prelude import *

            include("included.bob")
            assert Path(__file__).name == "Bobfile", __file__
        """)
    )
    (unique_tmp_path / "included.bob").touch()

    configure(builddir, bobfile)


def test_configure_subbob_error(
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

            src_in("inside")
            raise RuntimeError("subbob exception")
        """)
    )

    with pytest.raises(RuntimeError, match="subbob exception"):
        configure(builddir, bobfile)


def test_configure_missing_config(bobfile: Path, builddir: Path) -> None:
    bobfile.write_text(
        dedent("""
            from bob.prelude import *

            config("NAME", required=True)
        """)
    )

    with pytest.raises(ValueError, match='Missing required config "NAME"'):
        configure(builddir, bobfile)


def test_configure_missing_import(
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

            use("thing")
        """)
    )

    with pytest.raises(ValueError, match='Missing required import "thing"'):
        configure(builddir, bobfile)
