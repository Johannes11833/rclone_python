import pytest
from rclone_python import rclone
from rclone_python.hash_types import HashTypes
from rclone_python.utils import Config, ExitCode, RcloneException


@pytest.mark.parametrize(
    "command",
    [
        lambda missing, out: rclone.ls(missing),
        lambda missing, out: rclone.copy(missing, out, show_progress=False),
        lambda missing, out: rclone.copy(missing, out, show_progress=True),
        lambda missing, out: rclone.hash(HashTypes.md5, missing),
    ],
    ids=["ls", "copy", "copy_with_progress", "hash"],
)
def test_dir_not_found(tmp_path, command):
    with pytest.raises(RcloneException) as e:
        command(tmp_path / "missing", tmp_path / "out")

    assert e.value.exit_code == ExitCode.DIR_NOT_FOUND


def test_no_files_transferred(tmp_path):
    (tmp_path / "in").mkdir()

    with pytest.raises(RcloneException) as e:
        rclone.copy(
            tmp_path / "in",
            tmp_path / "out",
            show_progress=False,
            args=["--error-on-no-transfer"],
        )

    assert e.value.exit_code == ExitCode.NO_FILES_TRANSFERRED


@pytest.mark.parametrize(
    "command",
    [
        lambda path: rclone.ls(path, args=["--not-a-flag"]),
        lambda path: rclone.check(path, path, args=["--not-a-flag"]),
    ],
    ids=["ls", "check"],
)
def test_usage_error(tmp_path, command):
    with pytest.raises(RcloneException) as e:
        command(tmp_path)

    assert e.value.exit_code == ExitCode.USAGE_ERROR


def test_uncategorized_error():
    with pytest.raises(RcloneException) as e:
        rclone.ls("this_remote_does_not_exist:")

    assert e.value.exit_code == ExitCode.UNCATEGORIZED_ERROR


def test_rclone_not_started(monkeypatch, tmp_path):
    # not executable, so it can't be started
    executable = tmp_path / "rclone"
    executable.touch()
    monkeypatch.setattr(Config(), "executable_path", executable)

    with pytest.raises(RcloneException) as e:
        rclone.ls(tmp_path)

    assert e.value.exit_code is None


def test_exit_code_is_optional():
    assert RcloneException("description", "error").exit_code is None
