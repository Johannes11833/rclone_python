import pytest
from rclone_python import rclone
from rclone_python.utils import ExitCode, RcloneException, split_path


@pytest.fixture(params=["local", "s3"])
def folder(request, tmp_path, tmp_remote_folder):
    """A folder that contains "file.txt" and "sub folder/file.txt"."""
    (tmp_path / "sub folder").mkdir()
    (tmp_path / "file.txt").write_text("hello")
    (tmp_path / "sub folder" / "file.txt").write_text("hello")

    if request.param == "local":
        return str(tmp_path)

    rclone.copy(tmp_path, tmp_remote_folder, show_progress=False)
    return tmp_remote_folder


def test_file(folder):
    item = rclone.stat(f"{folder}/file.txt")

    assert item["Name"] == item["Path"] == "file.txt"
    assert item["Size"] == 5
    assert item["IsDir"] is False
    assert rclone.exists(f"{folder}/file.txt")


@pytest.mark.parametrize("end", ["", "/"])
def test_folder(folder, end):
    item = rclone.stat(f"{folder}/sub folder{end}")

    assert item["Name"] == "sub folder"
    assert item["IsDir"] is True
    assert rclone.exists(f"{folder}/sub folder{end}")


@pytest.mark.parametrize(
    "path", ["missing", "missing/", "missing/file.txt", "file.txt/file.txt"]
)
def test_missing(folder, path):
    with pytest.raises(RcloneException) as e:
        rclone.stat(f"{folder}/{path}")

    assert e.value.exit_code == ExitCode.DIR_NOT_FOUND
    assert not rclone.exists(f"{folder}/{path}")


def test_buckets(default_test_setup, tmp_remote_folder):
    remote = default_test_setup.remote_name
    bucket = default_test_setup.remote_test_data_dir
    rclone.mkdir(bucket)

    assert rclone.exists(f"{remote}:")
    assert rclone.exists(bucket)
    assert not rclone.exists(f"{remote}:missing-bucket")
    assert not rclone.exists(f"{remote}:missing-bucket/folder")


def test_exists_raises_other_errors():
    # it is unknown if the path exists
    with pytest.raises(RcloneException) as e:
        rclone.exists("this_remote_does_not_exist:file.txt")

    assert e.value.exit_code == ExitCode.UNCATEGORIZED_ERROR


def test_relative_path(tmp_path, monkeypatch):
    (tmp_path / "file.txt").touch()
    monkeypatch.chdir(tmp_path)

    assert rclone.exists("file.txt")
    assert rclone.exists(".")
    assert not rclone.exists("missing")


def test_symbolic_links(tmp_path):
    (tmp_path / "folder").mkdir()
    try:
        (tmp_path / "link").symlink_to(tmp_path / "folder", target_is_directory=True)
        (tmp_path / "broken").symlink_to(tmp_path / "missing")
    except OSError:
        pytest.skip("not allowed to create symbolic links")

    assert rclone.stat(tmp_path / "link")["Name"] == "link"
    assert not rclone.exists(tmp_path / "broken")


@pytest.mark.parametrize(
    "path,expected",
    [
        ("remote:", ("remote:", "")),
        ("remote:file", ("remote:", "file")),
        ("remote:a/b", ("remote:a/", "b")),
        ("remote:a/b/", ("remote:a/", "b")),
        ("remote:/b", ("remote:/", "b")),
        ("remote:/", ("remote:/", "")),
        ("remote:a/..", ("remote:a/..", "")),
        ("remote:a:b/c:d", ("remote:a:b/", "c:d")),
        ("my remote:a", ("my remote:", "a")),
        (":memory:a/b", (":memory:a/", "b")),
        (
            ':s3,endpoint="http://localhost:1":',
            (':s3,endpoint="http://localhost:1":', ""),
        ),
        (
            "s3,endpoint='http://localhost:1',env_auth:a/b",
            ("s3,endpoint='http://localhost:1',env_auth:a/", "b"),
        ),
    ],
)
@pytest.mark.parametrize("windows", [True, False])
def test_split_path(path, expected, windows):
    assert split_path(path, windows=windows) == (*expected, False)


@pytest.mark.parametrize("path", ["file", "a/b:c", "./a:b", "/a/b"])
def test_split_local_path(path):
    assert split_path(path)[2] is True


def test_split_windows_drive():
    assert split_path(r"C:\data", windows=True)[2] is True
