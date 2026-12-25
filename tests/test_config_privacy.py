import os
import stat

import pytest
from typer.testing import CliRunner

from fastrecvsms import config
from fastrecvsms.cli import app


@pytest.fixture
def local_config(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.delenv("FASTRECVSMS_5SIM_API_KEY", raising=False)
    monkeypatch.delenv("FASTRECVSMS_SMS_ACTIVATE_API_KEY", raising=False)
    return config.Config()


def test_show_hides_fragments_and_path(local_config, tmp_path, monkeypatch):
    local_config.set_api_key("5sim", "prefix-private-tail")
    monkeypatch.setenv("FASTRECVSMS_5SIM_API_KEY", "environment-fixture")
    run = CliRunner().invoke(app, ["config", "show"])
    assert run.exit_code == 0
    assert "Environment + saved" in run.output
    assert "Not configured" in run.output
    for private in ["prefix", "tail", "environment-fixture", str(tmp_path)]:
        assert private not in run.output


def test_removal_preserves_other_provider_and_environment(local_config, monkeypatch):
    local_config.set_api_key("5sim", "first-fixture")
    local_config.set_api_key("sms-activate", "second-fixture")
    monkeypatch.setenv("FASTRECVSMS_5SIM_API_KEY", "environment-fixture")
    run = CliRunner().invoke(app, ["config", "remove-key", "5sim"], input="y\n")
    assert run.exit_code == 0
    assert "environment variable" in run.output
    assert "fixture" not in run.output
    assert "first-fixture" not in config.CONFIG_FILE.read_text()
    assert config.Config().get_api_key("sms-activate") == "second-fixture"
    assert config.Config().get_api_key("5sim") == "environment-fixture"


def test_removal_defaults_to_no_change(local_config):
    local_config.set_api_key("5sim", "fixture")
    before = config.CONFIG_FILE.read_bytes()
    run = CliRunner().invoke(app, ["config", "remove-key", "5sim"], input="\n")
    assert run.exit_code == 0
    assert "No changes made" in run.output
    assert config.CONFIG_FILE.read_bytes() == before


@pytest.mark.skipif(os.name == "nt", reason="Unix permissions")
def test_private_permissions_on_existing_file(local_config):
    config.CONFIG_FILE.write_text("")
    local_config.save()
    assert stat.S_IMODE(config.CONFIG_FILE.stat().st_mode) == 0o600


def test_failed_save_keeps_previous_file(local_config, monkeypatch, tmp_path):
    local_config.save()
    before = config.CONFIG_FILE.read_bytes()

    def fail(data, file):
        file.write(b"incomplete")
        raise OSError("fixture")

    monkeypatch.setattr(config.tomli_w, "dump", fail)
    with pytest.raises(OSError):
        local_config.save()
    assert config.CONFIG_FILE.read_bytes() == before
    assert list(tmp_path.iterdir()) == [config.CONFIG_FILE]


def test_malformed_config_does_not_echo_content(local_config):
    config.CONFIG_FILE.write_text("invalid fixture")
    run = CliRunner().invoke(app, ["config", "show"])
    assert run.exit_code == 1
    assert "Cannot read" in run.output
    assert "fixture" not in run.output


def test_invalid_config_structure_does_not_echo_content(local_config):
    config.CONFIG_FILE.write_text('providers = "private fixture"')
    run = CliRunner().invoke(app, ["config", "show"])
    assert run.exit_code == 1
    assert "Invalid configuration" in run.output
    assert "fixture" not in run.output
