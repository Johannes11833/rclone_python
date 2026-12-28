import pytest
from rclone_python import rclone, utils


@pytest.fixture
def folder(tmp_path):
    # local folders are used, as S3 does not support empty folders
    #
    # data
    # ├── a
    # │   └── b         (empty)
    # └── c
    #     └── file.txt
    folder = tmp_path / "data"
    (folder / "a" / "b").mkdir(parents=True)
    (folder / "c").mkdir()
    (folder / "c" / "file.txt").write_text("some text")
    return folder


def get_content(folder):
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*"))


def test_rmdir(folder):
    rclone.rmdir(folder / "a" / "b")

    assert get_content(folder) == ["a", "c", "c/file.txt"]


@pytest.mark.parametrize("name", ["a", "c", "does_not_exist"])
def test_rmdir_fails(folder, name):
    before = get_content(folder)

    with pytest.raises(utils.RcloneException):
        rclone.rmdir(folder / name)

    assert get_content(folder) == before


def test_rmdirs_keeps_files(folder):
    rclone.rmdirs(folder)

    assert get_content(folder) == ["c", "c/file.txt"]


@pytest.mark.parametrize("leave_root", [False, True])
def test_rmdirs_leave_root(folder, leave_root):
    rclone.rmdirs(folder / "a", leave_root=leave_root)

    assert (folder / "a").exists() is leave_root
    assert not (folder / "a" / "b").exists()


@pytest.mark.parametrize("command", [rclone.rmdir, rclone.rmdirs])
def test_args(folder, command):
    before = get_content(folder)
    command(folder / "a" / "b", args=["--dry-run"])

    assert get_content(folder) == before
