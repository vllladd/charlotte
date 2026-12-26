"""Step A.1 CLI golden tests: run FILE --input STR --fuel N."""

from click.testing import CliRunner

from src.cli.main import cli


def invoke(tmp_path, source, *args):
    file = tmp_path / "prog.txt"
    file.write_text(source, encoding="utf-8")
    return CliRunner().invoke(cli, ["run", str(file), *args])


def test_cli_cat(tmp_path):
    result = invoke(tmp_path, "", "--input", "hello")
    assert result.exit_code == 0
    assert result.stdout == "hello"


def test_cli_char_one(tmp_path):
    result = invoke(tmp_path, "e2|bhb.\n")
    assert result.exit_code == 0
    assert result.stdout == "\x01"


def test_cli_g_emptiness(tmp_path):
    assert invoke(tmp_path, "g", "--input", "").stdout == "a"
    assert invoke(tmp_path, "g", "--input", "x").stdout == ""


def test_cli_divergence_has_no_output(tmp_path):
    result = invoke(tmp_path, "e0|", "--input", "e0|", "--fuel", "200")
    assert result.exit_code == 1
    assert result.stdout == ""


def test_cli_invalid_source(tmp_path):
    result = invoke(tmp_path, "A")
    assert result.exit_code != 0
    assert "invalid source char" in result.stderr


def test_cli_h_beyond_unicode_falls_back_to_codepoints(tmp_path):
    result = invoke(tmp_path, "h", "--input", "\U0010ffff")
    assert result.exit_code == 0
    assert result.stdout.strip() == "1114112"


def test_cli_whitespace_and_dot_preprocessing(tmp_path):
    result = invoke(tmp_path, " b . \n", "--input", "zz")
    assert result.exit_code == 0
    assert result.stdout == "\x00"
