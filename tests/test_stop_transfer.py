import subprocess
import sys
import threading
import time
import pytest
from rich.progress import Progress
from rclone_python import rclone, utils


class ListenerError(Exception):
    pass


def start_sleep():
    return subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(20)"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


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
@pytest.mark.parametrize("exception", [ListenerError, KeyboardInterrupt])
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


@pytest.mark.parametrize("show_progress", [False, True])
@pytest.mark.parametrize(
    "command",
    [rclone.copy, rclone.copyto, rclone.move, rclone.moveto, rclone.sync],
)
def test_stop_event(tmp_remote_folder, tmp_path, processes, command, show_progress):
    # without stopping it, the transfer would take 20 seconds
    content = b"a" * 20_000_000
    (tmp_path / "file").write_bytes(content)
    stop_event = threading.Event()

    with pytest.raises(utils.TransferStopped):
        command(
            tmp_path,
            tmp_remote_folder,
            listener=lambda update: stop_event.set(),
            show_progress=show_progress,
            args=["--bwlimit 1M"],
            stop_event=stop_event,
        )

    assert processes[-1].returncode not in (None, 0)
    assert (tmp_path / "file").read_bytes() == content
    assert rclone.ls(tmp_remote_folder) == []


def test_stop_event_without_output(monkeypatch):
    # rclone does not output anything, e.g. because of the flag --log-file
    monkeypatch.setattr(utils, "start_rclone", lambda command: start_sleep())
    stop_event = threading.Event()
    threading.Timer(0.5, stop_event.set).start()
    start = time.monotonic()

    with pytest.raises(utils.TransferStopped):
        rclone.copy("a", "b", show_progress=False, stop_event=stop_event)

    assert time.monotonic() - start < 10


def test_stop_event_already_set(processes):
    stop_event = threading.Event()
    stop_event.set()

    with pytest.raises(utils.TransferStopped):
        rclone.copy("a", "b", stop_event=stop_event)

    # rclone was not started for the transfer
    assert not any("copy" in process.args for process in processes)


def test_stop_event_not_set(tmp_path):
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "file").write_text("some text")
    stop_event = threading.Event()

    rclone.copy(tmp_path / "in", tmp_path / "out", stop_event=stop_event)
    assert (tmp_path / "out" / "file").read_text() == "some text"

    # errors of rclone are not hidden
    with pytest.raises(utils.RcloneException):
        rclone.copy(tmp_path / "missing", tmp_path / "out", stop_event=stop_event)


def test_stop_event_after_completion(monkeypatch):
    # the transfer is successful, although the event was set at the end
    stop_event = threading.Event()

    def start(command):
        process = subprocess.Popen(
            [sys.executable, "-c", ""], stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        process.wait()
        stop_event.set()
        return process

    monkeypatch.setattr(utils, "start_rclone", start)
    rclone.copy("a", "b", show_progress=False, stop_event=stop_event)


def test_stop_rclone_that_does_not_react(monkeypatch):
    process = start_sleep()
    monkeypatch.setattr(process, "terminate", lambda: None)

    utils.stop_rclone(process, timeout=0.5)

    assert process.returncode not in (None, 0)
