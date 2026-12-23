from pathlib import Path
import shutil
import subprocess
import pytest
from unittest.mock import patch, MagicMock
from rclone_python import rclone, utils


@pytest.fixture(scope="module")
def CUSTOM_PATH(tmp_path_factory):
    """Copy the installed rclone binary to a custom location outside of PATH.
    The path contains a space to check that it is quoted correctly."""
    installed = shutil.which("rclone")
    assert installed is not None, "rclone must be installed to run the tests"

    return shutil.copy(installed, tmp_path_factory.mktemp("rclone bin"))


@pytest.fixture(autouse=True)
def reset_config(CUSTOM_PATH):
    """Ensure the singleton Config is reset to defaults before each test."""
    cfg = utils.Config()
    cfg.config_path = None
    cfg.executable_path = "rclone"
    yield
    # Reset again after test to avoid leak across files
    cfg.config_path = None
    cfg.executable_path = "rclone"


def test_set_executable_file(CUSTOM_PATH):
    """Test that set_executable_file correctly sets the executable path."""

    # Set custom executable
    rclone.set_executable_file(CUSTOM_PATH)

    # Get the config instance and verify the executable path was set
    config = utils.Config()
    assert config.executable_path == CUSTOM_PATH


def test_default_executable_path():
    """Test that the default executable path is 'rclone'."""
    config = utils.Config()
    # The default should be "rclone"
    assert config.executable_path == "rclone"


def test_set_executable_file_validation():
    """Test that set_executable_file validates the path when validate=True."""

    # Should raise FileNotFoundError for non-existent path
    with pytest.raises(FileNotFoundError):
        rclone.set_executable_file("/non/existent/path/rclone")

    # Should not raise when validate=False
    rclone.set_executable_file("/non/existent/path/rclone", validate=False)
    config = utils.Config()
    assert config.executable_path == "/non/existent/path/rclone"


def test_is_installed_with_custom_executable(tmp_path):
    """Test that is_installed() returns True when a valid custom executable is set."""

    # Create a fake executable file
    fake_rclone = tmp_path / "rclone.exe"
    fake_rclone.write_text("fake executable")

    # Mock which to return None (rclone not in PATH)
    with patch("rclone_python.rclone.which", return_value=None):
        # Without custom path, should return False
        assert rclone.is_installed() == False

        # Set custom executable path (skip validation since it's not a real executable)
        rclone.set_executable_file(str(fake_rclone), validate=False)

        # Now should return True
        assert rclone.is_installed() == True


def test_executable_used_in_command(CUSTOM_PATH):
    """Test that the custom executable is actually used when running rclone commands."""

    # Set custom executable (skip validation for mock path)
    rclone.set_executable_file(CUSTOM_PATH, validate=False)

    # Mock subprocess.run to capture the command being executed and bypass rclone presence check
    with patch("rclone_python.rclone.is_installed", return_value=True), patch(
        "rclone_python.utils.subprocess.run"
    ) as mock_run:
        # Setup mock to return successful result
        mock_process = MagicMock()
        mock_process.returncode = 0
        mock_process.stdout = "[]"
        mock_process.stderr = ""
        mock_run.return_value = mock_process

        rclone.get_remotes()

        # Verify that subprocess.run was called
        assert mock_run.called

        # Get the command that was executed
        call_args = mock_run.call_args
        executed_command = call_args[0][0]

        # Verify the custom executable is in the command
        assert CUSTOM_PATH in executed_command


@pytest.fixture
def custom_config(tmp_path):
    """Use a config file with a space in its path that contains a single local remote."""
    config_file = tmp_path / "my rclone.conf"
    config_file.write_text("[my_local]\ntype = local\n")
    utils.Config().config_path = config_file


def test_set_config_file_after_other_calls(tmp_path):
    """Test that the config file can be set and changed at any time, not only by the first call."""
    config_files = []
    for name in ("first", "second"):
        config_file = tmp_path / f"{name}.conf"
        config_file.write_text(f"[{name}]\ntype = local\n")
        config_files.append(config_file)

    # both calls already create the shared Config object
    rclone.set_executable_file("rclone", validate=False)
    rclone.version()

    rclone.set_config_file(config_files[0])
    assert rclone.get_remotes() == ["first:"]

    rclone.set_config_file(config_files[1])
    assert rclone.get_remotes() == ["second:"]


def test_command_with_spaces_in_paths(CUSTOM_PATH, custom_config):
    """Test that regular commands work if the executable and config paths contain spaces."""
    rclone.set_executable_file(CUSTOM_PATH)

    assert rclone.get_remotes() == ["my_local:"]


@pytest.mark.parametrize(
    "command",
    [rclone.copy, rclone.copyto, rclone.sync, rclone.move, rclone.moveto],
)
def test_transfer_with_custom_executable(CUSTOM_PATH, custom_config, tmp_path, command):
    """Test that transfers use the custom executable and work with spaces in paths."""
    rclone.set_executable_file(CUSTOM_PATH)

    source = tmp_path / "source"
    source.mkdir()
    (source / "file.txt").write_text("some text")
    destination = tmp_path / "destination"

    with patch.object(utils.subprocess, "Popen", wraps=subprocess.Popen) as popen_spy:
        command(f"my_local:{source}", destination, show_progress=False)

    assert popen_spy.call_args[1]["args"].startswith(f'"{CUSTOM_PATH}" ')
    assert Path(destination, "file.txt").read_text() == "some text"
