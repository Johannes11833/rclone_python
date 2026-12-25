import json
from typing import Dict

import pytest
from rclone_python.utils import extract_rclone_progress, split_args


@pytest.fixture()
def valid_rclone_stats_update():
    return {
        "bytes": 1,
        "totalBytes": 10e6,
        "speed": 3.1419,
        "transferring": [
            {
                "name": "hello world/file 1.1.file",
                "size": 6e6,
                "bytes": 1.1e6,
                "speed": 2.1e3,
            },
            {
                "name": "hello world/file 1.2.file",
                "size": 18e6,
                "bytes": 12.1e6,
                "speed": 1.3e3,
            },
        ],
    }


@pytest.mark.parametrize(
    "args,expected",
    [
        (None, []),
        ([], []),
        (["--links", "--transfers", "40"], ["--links", "--transfers", "40"]),
        (["--bwlimit 10M", "-v"], ["--bwlimit", "10M", "-v"]),
        (['--exclude "my file"'], ["--exclude", "my file"]),
        (['--exclude="my file"'], ["--exclude=my file"]),
        (["--exclude #tmp"], ["--exclude", "#tmp"]),
        (["--exclude $(id)"], ["--exclude", "$(id)"]),
    ],
)
@pytest.mark.parametrize("windows", [True, False])
def test_split_args(args, expected, windows):
    assert split_args(args, windows=windows) == expected


def test_split_args_windows_paths():
    args = [r"""--log-file "C:\my logs\it's.txt" """, r"--temp-dir C:\tmp"]

    assert split_args(args, windows=True) == [
        "--log-file",
        r"C:\my logs\it's.txt",
        "--temp-dir",
        r"C:\tmp",
    ]


def test_extract_rclone_progress_normal_update(valid_rclone_stats_update):
    # valid input where the total file size is already known
    input = valid_rclone_stats_update

    valid, output = extract_rclone_progress(
        json.dumps({"stats": input, "level": "info"})
    )
    assert valid
    assert output is not None
    # validate task summary
    assert output["total"] == pytest.approx(input["totalBytes"])
    assert output["sent"] == pytest.approx(input["bytes"])
    assert output["progress"] == pytest.approx(input["bytes"] / input["totalBytes"])
    assert output["transfer_speed"] == pytest.approx(input["speed"])
    assert output["rclone_output"] == input

    # validate individual task updates
    # we assume that the extract_rclone_progress function keeps the order of the tasks in the input
    for index in range(len(input["transferring"])):
        task_output = output["tasks"][index]
        task_input = input["transferring"][index]
        assert task_output["name"] == task_input["name"]
        assert task_output["total"] == pytest.approx(task_input["size"])
        assert task_output["sent"] == pytest.approx(task_input["bytes"])
        assert task_output["transfer_speed"] == pytest.approx(task_input["speed"])
        assert task_output["progress"] == pytest.approx(
            task_input["bytes"] / task_input["size"]
        )


def test_extract_rclone_progress_uninitialized(valid_rclone_stats_update):
    input = valid_rclone_stats_update

    # ----------------------- total size not yet available ----------------------- #
    # case 1: totalBytes is zero
    input["totalBytes"] = 0
    valid, output = extract_rclone_progress(json.dumps({"stats": input}))
    assert not valid
    assert output is None

    # case 2: totalBytes is not present
    input.pop("totalBytes")
    valid, output = extract_rclone_progress(json.dumps({"stats": input}))
    assert not valid
    assert output is None


def test_extract_rclone_progress_invalid_input(valid_rclone_stats_update):
    # --------------------------- valid json w/o stats --------------------------- #
    valid, output = extract_rclone_progress(
        json.dumps(
            {
                "level": "info",
                "message": "hello world!",
            }
        )
    )
    assert not valid and output is None

    # ------------------------------- invalid json ------------------------------- #
    valid, output = extract_rclone_progress(
        'this is not valid json { {"hello":"world"}}'
    )
    assert not valid and output is None
