import pytest
from rclone_python import rclone, utils


def read_bytes(remote_file, tmp_path):
    # cat only supports text
    local_file = tmp_path / "downloaded"
    rclone.copyto(remote_file, local_file, show_progress=False)
    return local_file.read_bytes()


@pytest.mark.parametrize(
    "content",
    [
        "some text",
        "äöü 你好 🚀",
        # line endings must not be changed
        "a\nb\r\nc\n",
        "",
        b"\x00\xff\xfe\r\n",
        # larger than the limit of 100 KiB, at which rclone starts to stream the upload
        bytes(range(256)) * 2000,
    ],
    ids=["text", "unicode", "line_endings", "empty", "bytes", "large"],
)
def test_rcat(tmp_remote_folder, tmp_path, content):
    remote_file = f"{tmp_remote_folder}/new folder/file"
    rclone.rcat(remote_file, content)

    expected = content.encode("utf-8") if isinstance(content, str) else content
    assert read_bytes(remote_file, tmp_path) == expected


def test_rcat_overwrites_file(tmp_remote_folder):
    remote_file = f"{tmp_remote_folder}/file.txt"

    rclone.rcat(remote_file, "a long first text")
    rclone.rcat(remote_file, "second")
    assert rclone.cat(remote_file) == "second"

    rclone.rcat(remote_file, "third", args=["--dry-run"])
    assert rclone.cat(remote_file) == "second"


def test_rcat_fails(tmp_path):
    # the content is larger than the buffer of the pipe, so rclone ends before it has read everything
    with pytest.raises(utils.RcloneException) as error:
        rclone.rcat(tmp_path / "file.txt", b"a" * 1_000_000, args=["--invalid-flag"])

    assert "unknown flag" in error.value.error_msg
    assert not (tmp_path / "file.txt").exists()
