import subprocess
import sys
import pytest
from rich.progress import Progress
from rclone_python import rclone, utils


class TransferStopped(Exception):
    pass


@pytest.fixture
def processes(monkeypatch):
    # collects all started rclone processes
    processes = []
    start_rclone = utils.start_rclone

    def start(*args, **kwargs):
        processes.append(start_rclone(*args, **kwargs))
        return processes[-1]

    monkeypatch.setattr(utils, "start_rclone", start)
    return processes


@pytest.mark.parametrize("show_progress", [False, True])
@pytest.mark.parametrize("exception", [TransferStopped, KeyboardInterrupt])
@pytest.mark.parametrize("command", [rclone.copy, rclone.move])
def test_exception_in_listener_stops_rclone(
    tmp_remote_folder, tmp_path, processes, command, exception, show_progress
):
    # without stopping it, the transfer would take 20 seconds
    content = b"a" * 20_000_000
    (tmp_path / "file").write_bytes(content)
    pbar = Progress() if show_progress else None

    def listener(update):
        raise exception

    with pytest.raises(exception):
        command(
            tmp_path,
            tmp_remote_folder,
            listener=listener,
            show_progress=show_progress,
            pbar=pbar,
            args=["--bwlimit 1M"],
        )

    transfer = processes[-1]
    assert transfer.returncode not in (None, 0)
    assert pbar is None or not pbar.live.is_started

    # the file was not transferred and must still exist
    assert (tmp_path / "file").read_bytes() == content
    assert rclone.ls(tmp_remote_folder) == []


def test_stop_rclone_that_does_not_react(monkeypatch):
    process = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(20)"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    monkeypatch.setattr(process, "terminate", lambda: None)

    utils.stop_rclone(process, timeout=0.5)

    assert process.returncode not in (None, 0)
