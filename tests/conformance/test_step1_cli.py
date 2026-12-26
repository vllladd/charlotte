"""CLI golden tests: run/trace FILE --input FILE --fuel N, and selfcheck."""

from click.testing import CliRunner

from src.cli.main import cli


def invoke(tmp_path, source, *args, input_text=None, command="run"):
    file = tmp_path / "prog.txt"
    file.write_text(source, encoding="utf-8")
    argv = [command, str(file), *args]
    if input_text is not None:
        inp = tmp_path / "input.txt"
        inp.write_text(input_text, encoding="utf-8")
        argv += ["--input", str(inp)]
    return CliRunner().invoke(cli, argv)


def test_cli_cat(tmp_path):
    result = invoke(tmp_path, "", input_text="hello")
    assert result.exit_code == 0
    assert result.stdout == "hello"


def test_cli_char_one(tmp_path):
    result = invoke(tmp_path, "e2|bhb.\n")
    assert result.exit_code == 0
    assert result.stdout == "\x01"


def test_cli_omitted_input_is_empty(tmp_path):
    result = invoke(tmp_path, "g")
    assert result.exit_code == 0
    assert result.stdout == "a"


def test_cli_g_emptiness(tmp_path):
    assert invoke(tmp_path, "g", input_text="").stdout == "a"
    assert invoke(tmp_path, "g", input_text="x").stdout == ""


def test_cli_divergence_has_no_output(tmp_path):
    result = invoke(tmp_path, "e0|", "--fuel", "200", input_text="e0|")
    assert result.exit_code == 1
    assert result.stdout == ""


def test_cli_invalid_source(tmp_path):
    result = invoke(tmp_path, "A")
    assert result.exit_code != 0
    assert "invalid source char" in result.stderr


def test_cli_h_beyond_unicode_falls_back_to_codepoints(tmp_path):
    result = invoke(tmp_path, "h", input_text="\U0010ffff")
    assert result.exit_code == 0
    assert result.stdout.strip() == "1114112"


def test_cli_whitespace_and_dot_preprocessing(tmp_path):
    result = invoke(tmp_path, " b . \n", input_text="zz")
    assert result.exit_code == 0
    assert result.stdout == "\x00"


# --- trace -------------------------------------------------------------------


def test_cli_trace_shows_reductions(tmp_path):
    result = invoke(tmp_path, "e1|aa", input_text="hi", command="trace")
    assert result.exit_code == 0
    assert "rule 5" in result.stdout
    assert "rule 1" in result.stdout
    assert 'result: "hi"' in result.stdout
    assert "4 steps" in result.stdout


def test_cli_trace_divergence(tmp_path):
    result = invoke(tmp_path, "e0|", "--fuel", "50", input_text="e0|", command="trace")
    assert result.exit_code == 1
    assert "rule 5" in result.stdout
    assert "diverged after 50 steps" in result.stderr


def test_cli_trace_pretty_prints_char_zero(tmp_path):
    result = invoke(tmp_path, "b.", command="trace")
    assert result.exit_code == 0
    assert 'result: "."' in result.stdout


# --- selfcheck -----------------------------------------------------------------


def test_cli_selfcheck_passes():
    result = CliRunner().invoke(cli, ["selfcheck"])
    assert result.exit_code == 0
    assert "cases agree" in result.stdout
