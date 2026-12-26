"""CLI golden tests for `build-lib`: emit recipes to stdout or as runnable
files, and verify the generated programs execute correctly via `run`.
"""

from click.testing import CliRunner

from src.cli.main import cli
from src.lib import build_library, encode_char, to_source


def test_build_lib_stdout_lists_recipes():
    result = CliRunner().invoke(cli, ["build-lib"])
    assert result.exit_code == 0
    for name in build_library():
        assert f"{name}: " in result.stdout


def test_build_lib_stdout_matches_generator():
    result = CliRunner().invoke(cli, ["build-lib"])
    assert result.exit_code == 0
    for name, program in build_library().items():
        assert f"{name}: {program}" in result.stdout


def test_build_lib_char_option():
    result = CliRunner().invoke(cli, ["build-lib", "--char", "5"])
    assert result.exit_code == 0
    assert f"char5: {to_source(encode_char(5))}" in result.stdout


def test_build_lib_rejects_negative_char():
    result = CliRunner().invoke(cli, ["build-lib", "--char", "-1"])
    assert result.exit_code != 0


def test_build_lib_out_writes_all_files(tmp_path):
    out = tmp_path / "lib"
    result = CliRunner().invoke(cli, ["build-lib", "--char", "3", "--out", str(out)])
    assert result.exit_code == 0
    for name in build_library(3):
        assert (out / f"{name}.txt").exists()


def run_file(path):
    return CliRunner().invoke(cli, ["run", str(path)])


def test_build_lib_generated_programs_run(tmp_path):
    out = tmp_path / "lib"
    CliRunner().invoke(cli, ["build-lib", "--out", str(out)])
    assert run_file(out / "char1.txt").stdout == "\x01"
    assert run_file(out / "char2.txt").stdout == "\x02"
    assert run_file(out / "concat_hostile.txt").stdout == "abhe"
    assert run_file(out / "call_k.txt").stdout == "bhe"
    assert run_file(out / "empty.txt").stdout == ""


def test_build_lib_char_beyond_source_alphabet_runs(tmp_path):
    out = tmp_path / "lib"
    CliRunner().invoke(cli, ["build-lib", "--char", "200", "--out", str(out)])
    result = run_file(out / "char200.txt")
    assert result.exit_code == 0
    assert result.stdout == "\u00c8"  # char 200
