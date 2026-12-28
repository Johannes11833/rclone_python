import logging
import pytest
from rclone_python import rclone, utils
from rclone_python.logs import logger
from rclone_python.remote_types import RemoteTypes


@pytest.fixture(autouse=True)
def config_file(tmp_path, monkeypatch):
    # use a temporary config, so the config of the user is not modified
    config_file = tmp_path / "rclone.conf"
    config_file.write_text(
        "[first]\ntype = sftp\nhost = example.com\nuser = me\n\n"
        "[second]\ntype = local\n"
    )
    monkeypatch.setenv("RCLONE_CONFIG", str(config_file))
    monkeypatch.setattr(utils.Config(), "config_path", None)
    return config_file


@pytest.mark.parametrize("name", ["first", "first:"])
def test_get_remote_config(name):
    assert rclone.get_remote_config(name) == {
        "type": "sftp",
        "host": "example.com",
        "user": "me",
    }


@pytest.mark.parametrize("name", ["first", "first:"])
def test_update_remote(name):
    rclone.update_remote(name, user="you", port=2222)

    assert rclone.get_remote_config("first") == {
        "type": "sftp",
        "host": "example.com",
        "user": "you",
        "port": "2222",
    }
    assert rclone.get_remotes() == ["first:", "second:"]


@pytest.mark.parametrize("name", ["first", "first:"])
def test_delete_remote(name):
    rclone.delete_remote(name)

    assert rclone.get_remotes() == ["second:"]


@pytest.mark.parametrize(
    "command", [rclone.get_remote_config, rclone.update_remote, rclone.delete_remote]
)
@pytest.mark.parametrize("name", ["unknown", "unknown:", "", ":"])
def test_unknown_remote(config_file, command, name):
    before = config_file.read_text()

    with pytest.raises(utils.RcloneException, match="was not found"):
        command(name)

    assert config_file.read_text() == before


def test_password_flags():
    # the flags decide if rclone obscures the password
    options = {"host": "example.com", "pass": "secret"}
    rclone.create_remote("plain", "sftp", args=["--no-obscure"], **options)
    rclone.create_remote("obscured", "sftp", args=["--obscure"], **options)

    assert rclone.get_remote_config("plain")["pass"] == "secret"
    assert rclone.get_remote_config("obscured")["pass"] != "secret"

    rclone.update_remote("obscured", args=["--no-obscure"], **{"pass": "new"})
    assert rclone.get_remote_config("obscured")["pass"] == "new"


@pytest.mark.parametrize(
    "credentials",
    [
        {"client_id": "id"},
        {"client_secret": "secret"},
        {"client_id": "id", "client_secret": "secret"},
    ],
)
def test_create_remote_client_credentials(credentials):
    # --non-interactive prevents that rclone starts the login
    rclone.create_remote(
        "drive", RemoteTypes.drive, args=["--non-interactive"], **credentials
    )

    config = rclone.get_remote_config("drive")
    assert {k: v for k, v in config.items() if k.startswith("client_")} == credentials


def test_create_remote_without_credentials_does_not_warn(caplog, monkeypatch):
    # otherwise caplog does not receive the messages
    monkeypatch.setattr(logger, "propagate", True)

    with caplog.at_level(logging.WARNING):
        rclone.create_remote("third", "local")

    assert not caplog.records


def test_option_values_are_not_exposed(caplog, monkeypatch):
    # otherwise caplog does not receive the messages
    monkeypatch.setattr(logger, "propagate", True)
    value = "my=secret value"
    # flags can contain secrets as well
    invalid = ["--invalid-flag=secret"]

    with caplog.at_level(logging.DEBUG, logger=logger.name):
        rclone.create_remote("third", "local", token=value)
        rclone.update_remote("second", token=value)

        with pytest.raises(utils.RcloneException) as create_error:
            rclone.create_remote("fourth", "local", args=invalid, token=value)
        with pytest.raises(utils.RcloneException) as update_error:
            rclone.update_remote("second", args=invalid, token=value)

    for text in (caplog.text, str(create_error.value), str(update_error.value)):
        assert "token=***" in text
        assert "secret" not in text

    # the values are only hidden in the messages, rclone still receives them
    assert rclone.get_remote_config("third")["token"] == value
    assert rclone.get_remote_config("second")["token"] == value
