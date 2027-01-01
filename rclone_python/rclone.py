import json
from pathlib import Path
import re
from functools import wraps
from shutil import which
import tempfile
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar, Union, cast

from rich.progress import Progress

from rclone_python import utils
from rclone_python.hash_types import HashTypes
from rclone_python.remote_types import RemoteTypes
from rclone_python.logs import logger

# tells type checkers that decorated functions keep their signature
F = TypeVar("F", bound=Callable[..., Any])


def __check_installed(func: F) -> F:
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not is_installed():
            raise Exception(
                "rclone is not installed on this system. Please install it here: https://rclone.org/"
            )

        return func(*args, **kwargs)

    return cast(F, wrapper)


def set_config_file(config_file: Union[str, Path]) -> None:
    """Change the config file used by this wrapper.

    Args:
        config_file (Union[str, Path]): The path to the rclone config file.
    """
    config = utils.Config()
    config.config_path = config_file


def set_executable_file(
    executable_file: Union[str, Path], validate: bool = True
) -> None:
    """Change the rclone executable path used by this wrapper.

    Args:
        executable_file (Union[str, Path]): The path to the rclone executable.
        validate (bool): If True, validates that the path exists. Defaults to True.

    Raises:
        FileNotFoundError: If validate is True and the executable path does not exist.
    """
    if validate:
        path = Path(executable_file)
        if not path.is_file():
            raise FileNotFoundError(
                f"Executable path '{executable_file}' does not exist"
            )

    config = utils.Config()
    config.executable_path = executable_file


def set_log_level(level: int) -> None:
    """Change the log level of this wrapper.

    Args:
        level (int): The log level to use.
    """
    logger.setLevel(level)


def is_installed() -> bool:
    """Check if rclone can be used.

    Returns:
        bool: True if rclone is installed on the system or a valid custom executable path is set.
    """
    # Check if rclone is in system PATH
    if which("rclone") is not None:
        return True

    # Check if a custom executable path was set
    config = utils.Config()
    if config.executable_path != "rclone":
        return Path(config.executable_path).is_file()

    return False


@__check_installed
def about(path: Union[str, Path]) -> Dict:
    """Get the storage usage of a remote, e.g. the total, used and free space.

    Args:
        path (Union[str, Path]): The local or remote path to examine, e.g. 'remote_name:'.

    Raises:
        RcloneException: Raised when the rclone command does not succeed.

    Returns:
        Dict: The storage properties, all sizes are in bytes. The available properties depend on the remote.
    """

    _, stdout, _ = utils.run_rclone_cmd(["about", "--json", "--", path])

    return json.loads(stdout)


@__check_installed
def check_remote_existing(remote_name: str) -> bool:
    """Check if a remote is already configured.

    Args:
        remote_name (str): The name of the remote, with or without the trailing ':'.

    Returns:
        bool: True if the remote exists, False otherwise.
    """
    # get the available remotes
    remotes = get_remotes()

    # add the trailing ':' if it is missing
    if not remote_name.endswith(":"):
        remote_name = f"{remote_name}:"

    return remote_name in remotes


@__check_installed
def create_remote(
    remote_name: str,
    remote_type: Union[str, RemoteTypes],
    client_id: Union[str, None] = None,
    client_secret: Union[str, None] = None,
    args: Optional[List[str]] = None,
    **kwargs: Any,
) -> None:
    """Creates a new remote with name, type and options.

    If the remote uses OAuth, this opens the browser and waits until the login is completed. The link for the login is
    also logged, in case that the browser can't be opened. The questions that rclone returns when using the flag
    "--non-interactive" are not supported.

    Args:
        remote_name (str): Name of the new remote.
        remote_type (Union[str, RemoteTypes]): The type of the remote (e.g. "onedrive", RemoteTypes.dropbox, ...)
        client_id (str, optional): OAuth Client Id.
        client_secret (str, optional): OAuth Client Secret.
        args (List[str], optional): Additional rclone flags, e.g. ["--obscure"] if a password is passed in plain text.
        **kwargs: Additional options of the remote, as used by the "rclone config create" command.

    Raises:
        RcloneException: Raised when the rclone command does not succeed.
        Exception: Raised when a remote with this name already exists.
    """
    if isinstance(remote_type, RemoteTypes):
        remote_type = remote_type.value

    if not check_remote_existing(remote_name):
        # set up the selected cloud
        command = ["config", "create", *utils.split_args(args), "--"]
        command += [remote_name, remote_type]

        if client_id:
            kwargs["client_id"] = client_id
        if client_secret:
            kwargs["client_secret"] = client_secret

        # add the options as key-value pairs
        for key, value in kwargs.items():
            command.append(f"{key}={value}")

        # run the setup command
        utils.run_rclone_cmd(command, stderr_listener=utils.log_login_link)
    else:
        raise Exception(
            f"A rclone remote with the name '{remote_name}' already exists!"
        )


@__check_installed
def get_remote_config(remote_name: str) -> Dict[str, str]:
    """Get the type and options of a remote from the config file.

    The result can contain credentials. Passwords are only obscured by rclone, which can be reversed, so treat the
    result as a secret.

    Args:
        remote_name (str): The name of the remote, with or without the trailing ':'.

    Raises:
        RcloneException: Raised when the remote is not in the config file or the rclone command does not succeed.

    Returns:
        Dict[str, str]: The options of the remote, e.g. {"type": "sftp", "host": "example.com"}.
    """
    name = _strip_colon(remote_name)
    _, stdout, _ = utils.run_rclone_cmd(["config", "dump"])
    remotes = json.loads(stdout)

    if name not in remotes:
        raise utils.RcloneException(
            f"The remote '{name}' was not found",
            "The rclone config file does not contain a remote with this name.",
        )

    return remotes[name]


@__check_installed
def update_remote(
    remote_name: str,
    args: Optional[List[str]] = None,
    **kwargs: Any,
) -> None:
    """Change options of an existing remote. All other options keep their value.

    If the remote uses OAuth, rclone also renews the login, which can open the browser. Use the option
    config_refresh_token="false" to avoid this.

    Args:
        remote_name (str): The name of the remote, with or without the trailing ':'.
        args (List[str], optional): Additional rclone flags, e.g. ["--obscure"].
        **kwargs: The options to change, as used by the "rclone config update" command.

    Raises:
        RcloneException: Raised when the remote is not in the config file or the rclone command does not succeed.
    """
    # rclone has no helpful error message for unknown remotes
    get_remote_config(remote_name)

    options = [f"{key}={value}" for key, value in kwargs.items()]
    utils.run_rclone_cmd(
        ["config", "update", *utils.split_args(args), "--"]
        + [_strip_colon(remote_name), *options],
        stderr_listener=utils.log_login_link,
    )


@__check_installed
def delete_remote(remote_name: str) -> None:
    """Delete a remote from the config file. The files on the remote are not deleted.

    Args:
        remote_name (str): The name of the remote, with or without the trailing ':'.

    Raises:
        RcloneException: Raised when the remote is not in the config file or the rclone command does not succeed.
    """
    # rclone does not report an error for unknown remotes
    get_remote_config(remote_name)

    utils.run_rclone_cmd(["config", "delete", "--", _strip_colon(remote_name)])


def _strip_colon(remote_name: str) -> str:
    """Removes the trailing ':', as the config commands of rclone expect only the name."""
    return remote_name[:-1] if remote_name.endswith(":") else remote_name


@__check_installed
def mkdir(
    path: Union[str, Path],
    args: Optional[List[str]] = None,
) -> None:
    """Create a folder if it doesn't already exist.

    Args:
        path (Union[str, Path]): The path of the folder to create. Use 'remote_name:path_on_remote' for paths on
            a remote.
        args (List[str], optional): Additional rclone flags, e.g. ["--transfers 8"].

    Raises:
        RcloneException: Raised when the rclone command does not succeed.
    """
    utils.run_rclone_cmd(["mkdir", *utils.split_args(args), "--", path])


@__check_installed
def cat(
    path: Union[str, Path],
    count: Optional[int] = None,
    head: Optional[int] = None,
    offset: Optional[int] = None,
    tail: Optional[int] = None,
    args: Optional[List[str]] = None,
) -> str:
    """Read the contents of a file.

    Args:
        path (Union[str, Path]): The path of the file. Use 'remote_name:path_on_remote' for paths on a remote.
        count (int, optional): Only return this number of characters.
        head (int, optional): Only return the first characters.
        offset (int, optional): Start at this position, or count from the end if it is negative.
        tail (int, optional): Only return the last characters.
        args (List[str], optional): Additional rclone flags, e.g. ["--transfers 8"].

    Raises:
        RcloneException: Raised when the rclone command does not succeed.

    Returns:
        str: The contents of the file.
    """
    flags = utils.split_args(args)

    if count is not None:
        flags.append(f"--count={count}")
    if head is not None:
        flags.append(f"--head={head}")
    if offset is not None:
        flags.append(f"--offset={offset}")
    if tail is not None:
        flags.append(f"--tail={tail}")

    _, stdout, _ = utils.run_rclone_cmd(["cat", *flags, "--", path])
    return stdout


@__check_installed
def rcat(
    path: Union[str, Path],
    content: Union[str, bytes],
    args: Optional[List[str]] = None,
) -> None:
    """Write text or bytes to a file, without the need for a local file. An existing file is overwritten and missing
    folders are created.

    The content has to fit into the memory and failed uploads are not retried. Use copyto for large files.

    Args:
        path (Union[str, Path]): The path of the file. Use 'remote_name:path_on_remote' for paths on a remote.
        content (Union[str, bytes]): The new content of the file. Text is saved using UTF-8.
        args (List[str], optional): Additional rclone flags, e.g. ["--dry-run"].

    Raises:
        RcloneException: Raised when the rclone command does not succeed.
    """
    if isinstance(content, str):
        content = content.encode("utf-8")

    utils.run_rclone_cmd(["rcat", *utils.split_args(args), "--", path], stdin=content)


def copy(
    in_path: Union[str, Path],
    out_path: Union[str, Path],
    ignore_existing: bool = False,
    show_progress: bool = True,
    listener: Optional[Callable[[Dict], None]] = None,
    args: Optional[List[str]] = None,
    pbar: Optional[Progress] = None,
    stop_event: Optional[threading.Event] = None,
) -> None:
    """Copy a file or the contents of a folder into the destination folder.

    Files that are identical in the source and destination are skipped. To rename a single file, use copyto instead.

    Args:
        in_path (Union[str, Path]): The source path. Use 'remote_name:path_on_remote' for paths on a remote.
        out_path (Union[str, Path]): The destination path. Use 'remote_name:path_on_remote' for paths on a remote.
        ignore_existing (bool, optional): If True, files that already exist in the destination are skipped.
        show_progress (bool, optional): If True, show a progress bar.
        listener (Callable[[Dict], None], optional): Called with every progress update. The dictionary contains the
            keys "progress" (0 to 1), "sent", "total" (in bytes), "transfer_speed" (in bytes per second),
            "tasks" (a list with the progress of the individual files) and "rclone_output" (the raw stats of rclone).
        args (List[str], optional): Additional rclone flags, e.g. ["--transfers 8"].
        pbar (rich.progress.Progress, optional): Use this progress bar instead of the default one.
        stop_event (threading.Event, optional): Set this event from another thread or the listener to stop the transfer.
            Files that are already transferred are kept.

    Raises:
        RcloneException: Raised when the rclone command does not succeed.
        TransferStopped: Raised when the transfer was stopped using the stop_event.
    """
    if args is None:
        args = []

    _rclone_transfer_operation(
        in_path,
        out_path,
        ignore_existing=ignore_existing,
        command="copy",
        command_descr="Copying",
        show_progress=show_progress,
        listener=listener,
        args=args,
        pbar=pbar,
        stop_event=stop_event,
    )


def copyto(
    in_path: Union[str, Path],
    out_path: Union[str, Path],
    ignore_existing: bool = False,
    show_progress: bool = True,
    listener: Optional[Callable[[Dict], None]] = None,
    args: Optional[List[str]] = None,
    pbar: Optional[Progress] = None,
    stop_event: Optional[threading.Event] = None,
) -> None:
    """Copy a file or the contents of a folder to the destination path.

    If the source is a file, the destination is the path of the new file, so it can be used to rename the file.
    For folders, this is identical to copy.

    Args:
        in_path (Union[str, Path]): The source path. Use 'remote_name:path_on_remote' for paths on a remote.
        out_path (Union[str, Path]): The destination path. Use 'remote_name:path_on_remote' for paths on a remote.
        ignore_existing (bool, optional): If True, files that already exist in the destination are skipped.
        show_progress (bool, optional): If True, show a progress bar.
        listener (Callable[[Dict], None], optional): Called with every progress update. The dictionary contains the
            keys "progress" (0 to 1), "sent", "total" (in bytes), "transfer_speed" (in bytes per second),
            "tasks" (a list with the progress of the individual files) and "rclone_output" (the raw stats of rclone).
        args (List[str], optional): Additional rclone flags, e.g. ["--transfers 8"].
        pbar (rich.progress.Progress, optional): Use this progress bar instead of the default one.
        stop_event (threading.Event, optional): Set this event from another thread or the listener to stop the transfer.
            Files that are already transferred are kept.

    Raises:
        RcloneException: Raised when the rclone command does not succeed.
        TransferStopped: Raised when the transfer was stopped using the stop_event.
    """
    if args is None:
        args = []

    _rclone_transfer_operation(
        in_path,
        out_path,
        ignore_existing=ignore_existing,
        command="copyto",
        command_descr="Copying",
        show_progress=show_progress,
        listener=listener,
        args=args,
        pbar=pbar,
        stop_event=stop_event,
    )


def move(
    in_path: Union[str, Path],
    out_path: Union[str, Path],
    ignore_existing: bool = False,
    show_progress: bool = True,
    listener: Optional[Callable[[Dict], None]] = None,
    args: Optional[List[str]] = None,
    pbar: Optional[Progress] = None,
    stop_event: Optional[threading.Event] = None,
) -> None:
    """Move a file or the contents of a folder into the destination folder.

    The files are deleted from the source after they were transferred. To rename a single file, use moveto instead.

    Args:
        in_path (Union[str, Path]): The source path. Use 'remote_name:path_on_remote' for paths on a remote.
        out_path (Union[str, Path]): The destination path. Use 'remote_name:path_on_remote' for paths on a remote.
        ignore_existing (bool, optional): If True, files that already exist in the destination are skipped.
        show_progress (bool, optional): If True, show a progress bar.
        listener (Callable[[Dict], None], optional): Called with every progress update. The dictionary contains the
            keys "progress" (0 to 1), "sent", "total" (in bytes), "transfer_speed" (in bytes per second),
            "tasks" (a list with the progress of the individual files) and "rclone_output" (the raw stats of rclone).
        args (List[str], optional): Additional rclone flags, e.g. ["--transfers 8"].
        pbar (rich.progress.Progress, optional): Use this progress bar instead of the default one.
        stop_event (threading.Event, optional): Set this event from another thread or the listener to stop the transfer.
            Files that are already transferred are kept.

    Raises:
        RcloneException: Raised when the rclone command does not succeed.
        TransferStopped: Raised when the transfer was stopped using the stop_event.
    """
    if args is None:
        args = []

    _rclone_transfer_operation(
        in_path,
        out_path,
        ignore_existing=ignore_existing,
        command="move",
        command_descr="Moving",
        show_progress=show_progress,
        listener=listener,
        args=args,
        pbar=pbar,
        stop_event=stop_event,
    )


def moveto(
    in_path: Union[str, Path],
    out_path: Union[str, Path],
    ignore_existing: bool = False,
    show_progress: bool = True,
    listener: Optional[Callable[[Dict], None]] = None,
    args: Optional[List[str]] = None,
    pbar: Optional[Progress] = None,
    stop_event: Optional[threading.Event] = None,
) -> None:
    """Move a file or the contents of a folder to the destination path.

    If the source is a file, the destination is the path of the new file, so it can be used to rename the file.
    For folders, this is identical to move.

    Args:
        in_path (Union[str, Path]): The source path. Use 'remote_name:path_on_remote' for paths on a remote.
        out_path (Union[str, Path]): The destination path. Use 'remote_name:path_on_remote' for paths on a remote.
        ignore_existing (bool, optional): If True, files that already exist in the destination are skipped.
        show_progress (bool, optional): If True, show a progress bar.
        listener (Callable[[Dict], None], optional): Called with every progress update. The dictionary contains the
            keys "progress" (0 to 1), "sent", "total" (in bytes), "transfer_speed" (in bytes per second),
            "tasks" (a list with the progress of the individual files) and "rclone_output" (the raw stats of rclone).
        args (List[str], optional): Additional rclone flags, e.g. ["--transfers 8"].
        pbar (rich.progress.Progress, optional): Use this progress bar instead of the default one.
        stop_event (threading.Event, optional): Set this event from another thread or the listener to stop the transfer.
            Files that are already transferred are kept.

    Raises:
        RcloneException: Raised when the rclone command does not succeed.
        TransferStopped: Raised when the transfer was stopped using the stop_event.
    """
    if args is None:
        args = []

    _rclone_transfer_operation(
        in_path,
        out_path,
        ignore_existing=ignore_existing,
        command="moveto",
        command_descr="Moving",
        show_progress=show_progress,
        listener=listener,
        args=args,
        pbar=pbar,
        stop_event=stop_event,
    )


def sync(
    src_path: Union[str, Path],
    dest_path: Union[str, Path],
    show_progress: bool = True,
    listener: Optional[Callable[[Dict], None]] = None,
    args: Optional[List[str]] = None,
    pbar: Optional[Progress] = None,
    stop_event: Optional[threading.Event] = None,
) -> None:
    """Make the destination identical to the source, only the destination is changed.

    Files that only exist in the destination are deleted. Files that are identical are skipped, which is tested by
    size and modification time or MD5SUM.

    Args:
        src_path (Union[str, Path]): The source path. Use 'remote_name:path_on_remote' for paths on a remote.
        dest_path (Union[str, Path]): The destination path. Use 'remote_name:path_on_remote' for paths on a remote.
        show_progress (bool, optional): If True, show a progress bar.
        listener (Callable[[Dict], None], optional): Called with every progress update. The dictionary contains the
            keys "progress" (0 to 1), "sent", "total" (in bytes), "transfer_speed" (in bytes per second),
            "tasks" (a list with the progress of the individual files) and "rclone_output" (the raw stats of rclone).
        args (List[str], optional): Additional rclone flags, e.g. ["--transfers 8"].
        pbar (rich.progress.Progress, optional): Use this progress bar instead of the default one.
        stop_event (threading.Event, optional): Set this event from another thread or the listener to stop the transfer.
            Files that are already transferred are kept.

    Raises:
        RcloneException: Raised when the rclone command does not succeed.
        TransferStopped: Raised when the transfer was stopped using the stop_event.
    """
    if args is None:
        args = []

    _rclone_transfer_operation(
        src_path,
        dest_path,
        command="sync",
        command_descr="Syncing",
        show_progress=show_progress,
        listener=listener,
        args=args,
        pbar=pbar,
        stop_event=stop_event,
    )


@__check_installed
def get_remotes() -> List[str]:
    """Get all configured remotes.

    Raises:
        RcloneException: Raised when the rclone command does not succeed.

    Returns:
        List[str]: The names of the remotes, including the trailing ':'.
    """
    _, stdout, _ = utils.run_rclone_cmd(["listremotes"])

    # one remote per line, the names can contain spaces
    return stdout.splitlines()


@__check_installed
def purge(path: Union[str, Path], args: Optional[List[str]] = None) -> None:
    """Delete a folder and everything in it. Unlike with delete, the folders are removed as well.

    Args:
        path (Union[str, Path]): The path of the folder. Use 'remote_name:path_on_remote' for paths on a remote.
        args (List[str], optional): Additional rclone flags, e.g. ["--transfers 8"].

    Raises:
        RcloneException: Raised when the rclone command does not succeed.
    """
    utils.run_rclone_cmd(["purge", *utils.split_args(args), "--", path])


@__check_installed
def delete(path: Union[str, Path], args: Optional[List[str]] = None) -> None:
    """Delete a file or all files in a folder and its subfolders. The folders themselves are not removed.

    Args:
        path (Union[str, Path]): The path of the file or folder. Use 'remote_name:path_on_remote' for paths on a remote.
        args (List[str], optional): Additional rclone flags, e.g. ["--transfers 8"].

    Raises:
        RcloneException: Raised when the rclone command does not succeed.
    """
    utils.run_rclone_cmd(["delete", *utils.split_args(args), "--", path])


@__check_installed
def rmdir(path: Union[str, Path], args: Optional[List[str]] = None) -> None:
    """Delete an empty folder. Use rmdirs to also delete empty subfolders or purge to delete a folder with its contents.

    Args:
        path (Union[str, Path]): The path of the folder. Use 'remote_name:path_on_remote' for paths on a remote.
        args (List[str], optional): Additional rclone flags, e.g. ["--dry-run"].

    Raises:
        RcloneException: Raised when the rclone command does not succeed, e.g. because the folder is not empty.
            Remotes without real folders, like S3, may ignore this instead.
    """
    utils.run_rclone_cmd(["rmdir", *utils.split_args(args), "--", path])


@__check_installed
def rmdirs(
    path: Union[str, Path],
    leave_root: bool = False,
    args: Optional[List[str]] = None,
) -> None:
    """Delete all empty folders in a folder, including the folder itself if it is empty afterwards. Files and the
    folders that contain them are kept.

    Args:
        path (Union[str, Path]): The path of the folder. Use 'remote_name:path_on_remote' for paths on a remote.
        leave_root (bool, optional): If True, keep the folder itself, even if it is empty.
        args (List[str], optional): Additional rclone flags, e.g. ["--dry-run"].

    Raises:
        RcloneException: Raised when the rclone command does not succeed.
    """
    flags = utils.split_args(args)
    if leave_root:
        flags.append("--leave-root")

    utils.run_rclone_cmd(["rmdirs", *flags, "--", path])


@__check_installed
def link(
    path: Union[str, Path],
    expire: Union[str, None] = None,
    unlink: bool = False,
    args: Optional[List[str]] = None,
) -> str:
    """Create, retrieve or remove a public link to a file or folder.

    Args:
        path (Union[str, Path]): The path of the file or folder. Use 'remote_name:path_on_remote' for paths on a remote.
        expire (str, optional): The time that the link will be valid, e.g. "7d" (not supported by all remotes).
        unlink (bool, optional): If True, remove an existing public link (not supported by all remotes).
        args (List[str], optional): Additional rclone flags, e.g. ["--transfers 8"].

    Raises:
        RcloneException: Raised when the rclone command does not succeed.

    Returns:
        str: The link to the file or folder.
    """
    flags = utils.split_args(args)

    # add optional parameters
    if expire is not None:
        flags.append(f"--expire={expire}")
    if unlink:
        flags.append("--unlink")

    _, stdout, _ = utils.run_rclone_cmd(["link", *flags, "--", path])

    return stdout


@__check_installed
def ls(
    path: Union[str, Path],
    max_depth: Union[int, None] = None,
    dirs_only: bool = False,
    files_only: bool = False,
    args: Optional[List[str]] = None,
) -> List[Dict[str, Union[int, str]]]:
    """List the files and folders in a folder.

    Args:
        path (Union[str, Path]): The path of the folder. Use 'remote_name:path_on_remote' for paths on a remote.
        max_depth (int, optional): Also list the contents of subfolders up to this depth. By default, only the
            items directly in the folder are listed. Use the flag "--recursive" in args to list everything.
        dirs_only (bool, optional): If True, only return folders.
        files_only (bool, optional): If True, only return files.
        args (List[str], optional): Additional rclone flags, e.g. ["--transfers 8"].

    Raises:
        RcloneException: Raised when the rclone command does not succeed.

    Returns:
        List[Dict[str, Union[int, str]]]: The properties of each item, e.g. "Path", "Name", "Size" (in bytes),
            "ModTime" and "IsDir".
    """
    flags = utils.split_args(args)

    # add optional parameters
    if max_depth is not None:
        flags.append(f"--max-depth={max_depth}")
    if dirs_only:
        flags.append("--dirs-only")
    if files_only:
        flags.append("--files-only")

    _, stdout, _ = utils.run_rclone_cmd(["lsjson", *flags, "--", path])
    return json.loads(stdout)


@__check_installed
def stat(
    path: Union[str, Path],
    args: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Get the properties of a single file or folder. Use ls to list the contents of a folder instead.

    Args:
        path (Union[str, Path]): The path of the file or folder. Use 'remote_name:path_on_remote' for paths on a remote.
        args (List[str], optional): Additional global rclone flags, e.g. ["--low-level-retries 1"].

    Raises:
        RcloneException: Raised when the rclone command does not succeed. If the path does not exist, the exit_code is
            ExitCode.DIR_NOT_FOUND.

    Returns:
        Dict[str, Any]: The properties of the item, e.g. "Path", "Name", "Size" (in bytes, -1 if unknown), "ModTime"
            and "IsDir". Some remotes do not store the modification time of folders, "ModTime" is the current time then.
    """
    parent, name, is_local = utils.split_path(path)
    flags = utils.split_args(args)
    if is_local:
        # otherwise, symbolic links are not found
        flags.append("--copy-links")

    # "lsjson --stat" is not used, as it also succeeds for missing folders on bucket-based remotes like S3
    options = json.dumps({"fs": parent, "remote": name})
    returncode, stdout, stderr = utils.run_rclone_cmd(
        ["rc", "--loopback", *flags, "--json", options, "--", "operations/stat"],
        raise_errors=False,
    )

    item = json.loads(stdout)["item"] if returncode == 0 else None
    if item is not None:
        return item

    # the path can't exist if its parent is a file
    if returncode == 0 or "is a file not a directory" in stderr:
        returncode = utils.ExitCode.DIR_NOT_FOUND
        stderr = stderr or "The path does not exist."

    raise utils.RcloneException(
        f"Failed to get the properties of {path}", stderr, int(returncode)
    )


@__check_installed
def exists(path: Union[str, Path], args: Optional[List[str]] = None) -> bool:
    """Check if a file or folder exists.

    Remotes like S3 can't store empty folders, so a folder only exists there while it contains files.

    Args:
        path (Union[str, Path]): The path of the file or folder. Use 'remote_name:path_on_remote' for paths on a remote.
        args (List[str], optional): Additional global rclone flags, e.g. ["--low-level-retries 1"].

    Raises:
        RcloneException: Raised when it can't be checked if the path exists, e.g. because there is no connection or the
            remote is not configured.

    Returns:
        bool: True if the path exists, False otherwise.
    """
    try:
        stat(path, args=args)
    except utils.RcloneException as e:
        if e.exit_code in (
            utils.ExitCode.DIR_NOT_FOUND,
            utils.ExitCode.FILE_NOT_FOUND,
        ):
            return False
        raise

    return True


@__check_installed
def size(
    path: Union[str, Path],
    args: Optional[List[str]] = None,
) -> Dict:
    """Returns the total size and number of objects in the path.

    Args:
        path (Union[str, Path]): The path to calculate the total size on.
        args (List[str], optional): Optional additional list of flags.

    Returns:
        Dict: Dictionary containing the file count, total file size in bytes and number of empty items.
    """
    _, stdout, _ = utils.run_rclone_cmd(
        ["size", "--json", *utils.split_args(args), "--", path]
    )
    return json.loads(stdout)


@__check_installed
def tree(
    path: Union[str, Path],
    args: Optional[List[str]] = None,
) -> str:
    """Returns the contents of the remote path in a tree like fashion.

    Args:
        path (Union[str, Path]): The path from which the tree should be generated
        args (List[str], optional): Optional additional list of flags.

    Returns:
        str: String containing the file tree.
    """
    _, stdout, _ = utils.run_rclone_cmd(["tree", *utils.split_args(args), "--", path])
    return stdout


@__check_installed
def hash(
    hash: Union[str, HashTypes],
    path: Union[str, Path],
    download: bool = False,
    checkfile: Optional[Union[str, Path]] = None,
    output_file: Optional[Union[str, Path]] = None,
    args: Optional[List[str]] = None,
) -> Union[None, str, bool, Dict[str, str], Dict[str, bool]]:
    """Produces a hashsum file for all the objects in the path.

    Args:
        hash (Union[str, HashTypes]): The hash algorithm to use, e.g. sha1. Depends on the backend used.
        path (Union[str, Path]): The path to the file/ folder to generate hashes for.
        download (bool, optional): Download the file and hash it locally. Useful when the backend does not support the
            selected hash algorithm.
        checkfile (Union[str, Path], optional): Validate hashes against a given SUM file instead of printing them.
        output_file (Union[str, Path], optional): Output hashsums to a file rather than the terminal (same format as
            the checkfile).
        args (List[str], optional): Optional additional list of flags.

    Raises:
        RcloneException: Raised when the rclone command does not succeed.

    Returns:
        Union[None, str, bool, Dict[str, str], Dict[str, bool]]: Depends on the inputs:

        - If output_file is set, nothing is returned.
        - If checkfile is set, a dictionary with the file names as keys. The values are True if the file is valid
          and False otherwise. For only a single file, True or False is directly returned.
        - Otherwise, a dictionary with the file names as keys and the hashsums as values. For only a single file,
          the hashsum is directly returned.
    """

    if isinstance(hash, HashTypes):
        hash = hash.value

    flags = utils.split_args(args)

    if download:
        flags.append("--download")

    if checkfile is not None:
        flags.append(f"--checkfile={checkfile}")

    if output_file is not None:
        flags.append(f"--output-file={output_file}")

    returncode, stdout, stderr = utils.run_rclone_cmd(
        ["hashsum", *flags, "--", hash, path], raise_errors=False
    )

    lines = stdout.splitlines()

    exception = False

    if returncode != 0:
        if checkfile is None:
            exception = True
        else:
            # validate that the checkfile command succeeded, by checking if the output has the expected form
            for l in lines:
                if not (l.startswith("= ") or l.startswith("* ")):
                    exception = True
                    break

    if exception:
        raise utils.RcloneException(
            f'hashsum command failed on path "{path}" with hash="{hash}"',
            stderr,
            returncode,
        )

    if output_file is None:
        # each line contains the hashsum first, followed by the name of the file
        hashsums = {}

        for l in lines:
            if len(l) > 0:
                # in checkfile mode only a single space separates key and value (key=matching, value=filename)
                # while in normal mode a double space is used.
                value, key = [item.strip() for item in l.split(" ", maxsplit=1)]

                if checkfile is None:
                    hashsums[key] = value
                else:
                    # in checkfile mode, value is '=' for valid and '*' for invalid files
                    hashsums[key] = value == "="

        # for only a single file return the value instead of the dict
        if len(hashsums) == 1:
            return next(iter(hashsums.values()))

        return hashsums


@__check_installed
def check(
    source: Union[str, Path],
    dest: Union[str, Path],
    combined: Optional[Union[str, Path]] = None,
    size_only: bool = False,
    download: bool = False,
    one_way: bool = False,
    args: Optional[List[str]] = None,
) -> Tuple[bool, List[Tuple[str, str]]]:
    """Checks the files in the source and destination match.

    Args:
        source (Union[str, Path]): The source path.
        dest (Union[str, Path]): The destination path.
        combined (Union[str, Path], optional): Path to the combined file. Defaults to None.
        size_only (bool, optional): Only compare the sizes not the hashes as well. Use this for a quick check. Defaults
            to False.
        download (bool, optional): Download the data from both remotes and check them against each other on the fly.
            This can be useful for remotes that don't support hashes or if you really want to check all the data.
            Defaults to False.
        one_way (bool, optional): Only check that files in the source match the files in the destination, not the other
            way around. This means that extra files in the destination that are not in the source will not be detected.
            Defaults to False.
        args (List[str], optional): Optional additional list of flags and arguments. Defaults to None.

    Raises:
        utils.RcloneException: Raised when the rclone command does not succeed.

    Returns:
        Tuple[bool, List[Tuple[str, str]]]: The bool is True if source and dest match. The list contains a symbol and
            the path of every file in both directories. The following symbols are used:

        - "=": The file is identical in the source and destination.
        - "-": The file is missing in the source, so it is only in the destination.
        - "+": The file is missing in the destination, so it is only in the source.
        - "*": The file is in the source and destination, but different.
        - "!": There was an error reading or hashing the source or destination.
    """
    flags = utils.split_args(args)
    if size_only:
        flags.append("--size-only")
    if download:
        flags.append("--download")
    if one_way:
        flags.append("--one-way")

    tmp = None
    if not combined:
        tmp = tempfile.TemporaryDirectory()
        combined = Path(tmp.name, "combined_file")
    # even if --combined is also specified by the user through args,
    # this one will be used as apparently rclone uses the last specification.
    flags.append(f"--combined={combined}")

    returncode, _, stderr = utils.run_rclone_cmd(
        ["check", *flags, "--", source, dest], raise_errors=False
    )

    logger.debug(f"Rclone check stderr output:\n{stderr}")

    # read the combined file and extract all elements
    combined_file = Path(combined)
    if returncode != 0 and not combined_file.is_file():
        raise utils.RcloneException(
            f'check command failed on source: "{source}" dest: "{dest}"',
            stderr,
            returncode,
        )
    out = [
        # the file holds the symbol followed by a space and then the filepath
        cast(Tuple[str, str], tuple(line.split(" ", maxsplit=1)))
        for line in combined_file.read_text().splitlines()
    ]

    if tmp:
        tmp.cleanup()

    return returncode == 0, out


@__check_installed
def version(
    check: bool = False,
    args: Optional[List[str]] = None,
) -> Union[str, Tuple[str, Optional[str], Optional[str]]]:
    """Get the rclone version number.

    Args:
        check (bool, optional): Whether to do an online check to compare your version with the latest release and the
            latest beta. Defaults to False.
        args (List[str], optional): Optional additional list of flags. Defaults to None.

    Returns:
        Union[str, Tuple[str, Optional[str], Optional[str]]]: When check is False, the installed version. When check
            is True, the installed, the latest and the latest beta version. The last two are None if the online check
            failed.
    """
    flags = utils.split_args(args)

    if check:
        flags.append("--check")

    _, stdout, stderr = utils.run_rclone_cmd(["version", *flags])

    if not check:
        return stdout.splitlines()[0].replace("rclone ", "")
    else:
        yours = re.findall(r"yours:\s+([\d.]+)", stdout)[0]
        latest = re.findall(r"latest:\s+([\d.]+)", stdout)
        latest = latest[0] if latest else None
        # beta version might include dashes and word characters e.g. '1.64.0-beta.7161.9169b2b5a'
        beta = re.findall(r"beta:\s+([.\w-]+)", stdout)
        beta = beta[0] if beta else None

        if not latest or not beta:
            logger.warning(
                f"Failed to get latest rclone versions. The following error was output by rclone:\n{stderr}"
            )

        return yours, latest, beta


@__check_installed
def _rclone_transfer_operation(
    in_path: Union[str, Path],
    out_path: Union[str, Path],
    command: str,
    command_descr: str,
    ignore_existing: bool = False,
    show_progress: bool = True,
    listener: Optional[Callable[[Dict], None]] = None,
    args: Optional[List[str]] = None,
    pbar: Optional[Progress] = None,
    stop_event: Optional[threading.Event] = None,
) -> None:
    """Executes the rclone transfer operation (e.g. copyto, move, ...) and displays the progress of every file.

    Args:
        in_path (Union[str, Path]): The source path to use. Specify the remote with 'remote_name:path_on_remote'
        out_path (Union[str, Path]): The destination path to use. Specify the remote with 'remote_name:path_on_remote'
        command (str): The rclone command to execute (e.g. copyto)
        command_descr (str): The description to this command that should be displayed.
        ignore_existing (bool, optional): If True, all existing files are ignored and not overwritten.
        show_progress (bool, optional): If true, show a progressbar.
        listener (Callable[[Dict], None], optional): An event-listener that is called with every update of rclone.
        args: List of additional arguments/ flags.
        pbar: a rich.Progress created under a parent live session
        stop_event: stops the transfer when it is set
    """
    prog_title = f"{command_descr} [bold magenta]{utils.shorten_filepath(in_path, 20)}[/bold magenta] to [bold magenta]{utils.shorten_filepath(out_path, 20)}"

    # add global rclone flags
    flags = ["--stats=0.1s", "--stats-unit=bytes", "--use-json-log", "-v"]
    if ignore_existing:
        flags.append("--ignore-existing")

    # optional named arguments/flags
    flags += utils.split_args(args)

    # execute the upload command
    process, errors = utils.rclone_progress(
        [command, *flags, "--", in_path, out_path],
        prog_title,
        listener=listener,
        show_progress=show_progress,
        pbar=pbar,
        stop_event=stop_event,
    )

    if process.wait() == 0:
        logger.info("Cloud upload completed.")
    else:
        raise utils.RcloneException(
            description=f"{command_descr} from {in_path} to {out_path} failed",
            error_msg="\n".join(errors),
            exit_code=process.returncode,
        )
