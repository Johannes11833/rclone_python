"""Paths and other values must be passed to rclone exactly as they are.
They must never be interpreted by a shell or be treated as flags."""

import json
import pytest
from rclone_python import rclone, utils
from rclone_python.hash_types import HashTypes

PAYLOADS = [
    "$(touch marker)",
    "`touch marker`",
    '"; touch marker; "',
    "' & touch marker &",
    # also works in the Windows shell
    '" & echo x > marker & "',
]

COMMANDS = {
    "about": rclone.about,
    "cat": rclone.cat,
    "rcat_path": lambda value: rclone.rcat(value, "some text"),
    "rcat_content": lambda value: rclone.rcat("path/file.txt", value),
    "delete": rclone.delete,
    "link": rclone.link,
    "link_expire": lambda value: rclone.link("path", expire=value),
    "ls": rclone.ls,
    "ls_args": lambda value: rclone.ls("path", args=[f"--exclude={value}"]),
    "mkdir": rclone.mkdir,
    "purge": rclone.purge,
    "rmdir": rclone.rmdir,
    "rmdirs": rclone.rmdirs,
    "size": rclone.size,
    "tree": rclone.tree,
    "hash": lambda value: rclone.hash(HashTypes.md5, value),
    "hash_type": lambda value: rclone.hash(value, "path"),
    "hash_checkfile": lambda value: rclone.hash("md5", "path", checkfile=value),
    "hash_output": lambda value: rclone.hash("md5", "path", output_file=value),
    "check_source": lambda value: rclone.check(value, "path"),
    "check_dest": lambda value: rclone.check("path", value),
    "check_combined": lambda value: rclone.check("path", "path", combined=value),
    "create_remote_name": lambda value: rclone.create_remote(value, "local"),
    "create_remote_type": lambda value: rclone.create_remote("name", value),
    "create_remote_option": lambda value: rclone.create_remote(
        "name", "local", description=value
    ),
    "get_remote_config": rclone.get_remote_config,
    "update_remote_name": lambda value: rclone.update_remote(value, description="a"),
    "update_remote_option": lambda value: rclone.update_remote(
        "existing", description=value
    ),
    "delete_remote": rclone.delete_remote,
    "copy_source": lambda value: rclone.copy(value, "out", show_progress=False),
    "copy_dest": lambda value: rclone.copy("path", value, show_progress=False),
    "copyto": lambda value: rclone.copyto(value, "out", show_progress=False),
    "move": lambda value: rclone.move(value, "out", show_progress=False),
    "moveto": lambda value: rclone.moveto(value, "out", show_progress=False),
    "sync": lambda value: rclone.sync(value, "out", show_progress=False),
}


@pytest.fixture(autouse=True)
def isolated_folder(tmp_path, monkeypatch):
    # run in an empty folder and with a config that only contains a local remote
    monkeypatch.chdir(tmp_path)
    config_file = tmp_path / "rclone.conf"
    config_file.write_text("[existing]\ntype = local\n")
    monkeypatch.setenv("RCLONE_CONFIG", str(config_file))

    (tmp_path / "path").mkdir()
    (tmp_path / "path" / "file.txt").write_text("some text")
    return tmp_path


@pytest.mark.parametrize("payload", PAYLOADS)
@pytest.mark.parametrize("command", COMMANDS.values(), ids=COMMANDS.keys())
def test_no_shell_execution(isolated_folder, command, payload):
    try:
        command(payload)
    except (utils.RcloneException, ValueError):
        # most of the payloads are no valid input, they just must not be executed
        pass

    assert not (isolated_folder / "marker").exists()


@pytest.mark.parametrize("name", [*PAYLOADS, "$HOME", "back\\slash", "--dry-run"])
def test_special_file_names(isolated_folder, name):
    if utils.IS_WINDOWS and any(char in name for char in '<>:"/\\|?*'):
        pytest.skip("not allowed in file names on Windows")

    source = isolated_folder / name
    source.mkdir()
    (source / "a.txt").write_text("some text")

    # relative paths are used on purpose, so that the name is at the start of the argument
    assert [file["Path"] for file in rclone.ls(name)] == ["a.txt"]
    assert rclone.cat(f"{name}/a.txt") == "some text"
    assert rclone.size(name)["count"] == 1

    rclone.copy(name, f"copies/{name}", show_progress=False)
    assert (isolated_folder / "copies" / name / "a.txt").read_text() == "some text"
    assert rclone.check(name, f"copies/{name}") == (True, [("=", "a.txt")])

    rclone.purge(name)
    assert not source.exists()


def test_create_remote_option_is_unchanged():
    value = """a "b" 'c' $(d) `e` $HOME f=g"""
    rclone.create_remote("name", "local", description=value)

    _, config, _ = utils.run_rclone_cmd(["config", "dump"])
    assert json.loads(config)["name"]["description"] == value


def test_args_of_caller_are_not_modified():
    args = ["--fast-list"]
    rclone.ls("path", max_depth=1, args=args)

    assert args == ["--fast-list"]
