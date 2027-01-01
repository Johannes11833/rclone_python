import json
import os
import re
import shlex
import subprocess
import threading
from enum import IntEnum
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union
from rich.progress import Progress, TaskID, Task
from pathlib import Path
from rclone_python.logs import logger

from rich.progress import (
    Progress,
    TextColumn,
    BarColumn,
    TaskProgressColumn,
    TimeRemainingColumn,
    SpinnerColumn,
    DownloadColumn,
)

IS_WINDOWS = os.name == "nt"


class ExitCode(IntEnum):
    """The exit codes of the latest rclone version, which describe why a command failed.

    Older versions of rclone use the codes 1 and 2 the other way around.
    The codes are documented here: https://rclone.org/docs/#exit-code
    """

    UNCATEGORIZED_ERROR = 1
    """Any error that has no other exit code."""
    USAGE_ERROR = 2
    """The command is invalid, e.g. because of an unknown flag."""
    DIR_NOT_FOUND = 3
    """The source or destination folder was not found."""
    FILE_NOT_FOUND = 4
    """The source or destination file was not found."""
    RETRY_ERROR = 5
    """A temporary error, trying again may help."""
    NO_RETRY_ERROR = 6
    """An error of an operation that can't or should not be tried again."""
    FATAL_ERROR = 7
    """A serious error that trying again will not fix, e.g. a suspended account."""
    TRANSFER_EXCEEDED = 8
    """The limit set by --max-transfer was reached."""
    NO_FILES_TRANSFERRED = 9
    """The command succeeded, but no files were transferred. Only used with --error-on-no-transfer."""
    DURATION_EXCEEDED = 10
    """The limit set by --max-duration was reached."""


class RcloneException(ChildProcessError):
    """Raised when a rclone command does not succeed.

    Attributes:
        description (str): Describes which operation failed.
        error_msg (str): The error message of rclone.
        exit_code (int, optional): The exit code of rclone, which can be compared with ExitCode. None if the error was
            not reported by rclone, e.g. because it could not be started.
    """

    def __init__(
        self, description: str, error_msg: str, exit_code: Optional[int] = None
    ):
        self.description = description
        self.error_msg = error_msg
        self.exit_code = exit_code
        super().__init__(f"{description}. Error message: \n{error_msg}")


class TransferStopped(Exception):
    """Raised when a transfer was stopped using the stop_event."""


# ---------------------------------------------------------------------------- #
#                               General Functions                              #
# ---------------------------------------------------------------------------- #


class Config:
    """Config set up as singleton"""

    _instance = None
    _initialized = False
    config_path: Optional[Union[str, Path]] = None
    executable_path: Union[str, Path] = "rclone"

    def __new__(cls, *args, **kwargs):
        """Create a new instance of the Config class if it doesn't exist yet."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(
        self,
        config_path: Optional[Union[str, Path]] = None,
        executable_path: Optional[Union[str, Path]] = None,
    ):
        if not self._initialized:
            self.config_path = config_path
            if executable_path is not None:
                self.executable_path = executable_path
            self.__class__._initialized = True


def split_args(args: Optional[List[str]], windows: bool = IS_WINDOWS) -> List[str]:
    """Splits user provided arguments like "--bwlimit 10M" into separate items, as required to run a
    command without a shell. Quotes can be used for values with spaces, e.g. '--exclude "my file"'.
    """
    lexer = shlex.shlex(" ".join(args or []), posix=True)
    lexer.whitespace_split = True
    lexer.commenters = ""

    if windows:
        # backslashes separate folders and single quotes have no special meaning
        lexer.escape = ""
        lexer.quotes = '"'

    return list(lexer)


def split_path(
    path: Union[str, Path], windows: bool = IS_WINDOWS
) -> Tuple[str, str, bool]:
    """Splits a path into its parent folder and its name. The name is empty for the root of a remote or file system.

    Returns:
        Tuple[str, str, bool]: The parent folder, the name and if it is a local path.
    """
    path = str(path)

    # "name:" or a connection string like ":s3,endpoint='http://localhost:9000':", which can contain quoted values
    remote = re.match(
        r"""[:]?[^:/\\,"']+(,("[^"]*"|'[^']*'|[^:"'])*)?:""",
        path,
    )
    # a single letter is a drive on Windows
    if remote is None or (windows and re.match(r"[A-Za-z]:", path)):
        parent, name = os.path.split(os.path.abspath(path))
        return parent, name, True

    name = path[remote.end() :].rstrip("/").rpartition("/")[2]
    if name in ("", ".", ".."):
        return path, "", False

    parent = path[: len(path.rstrip("/")) - len(name)]
    return parent, name, False


def get_base_command() -> List[str]:
    """Returns the start of every rclone command: the executable and, if set by the user, the config file."""
    config = Config()
    base_command = [str(config.executable_path)]

    # without this flag, the default rclone config path is used
    if config.config_path is not None:
        base_command.append(f"--config={config.config_path}")

    return base_command


def redact_command(command: Sequence[Union[str, Path]]) -> List[str]:
    """Hides the values of all key=value items of config commands, as they can contain passwords or tokens.
    The result must only be used for logs and error messages."""
    items = [str(item) for item in command]
    if items[:1] != ["config"]:
        return items

    return [f"{item.split('=', 1)[0]}=***" if "=" in item else item for item in items]


def start_rclone(command: Sequence[Union[str, Path]], **kwargs) -> subprocess.Popen:
    """Starts rclone with the given list of arguments and captures its output.

    The command must never be run using a shell (shell=True), as this would execute
    commands that are contained in paths, e.g. "remote:$(command)".
    """
    full_command = get_base_command() + [str(item) for item in command]

    logger.debug(f"Running command: {get_base_command() + redact_command(command)}")

    if IS_WINDOWS:
        # do not open a console window when used in GUI applications
        startupinfo = subprocess.STARTUPINFO()  # type: ignore
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW  # type: ignore
        startupinfo.wShowWindow = subprocess.SW_HIDE  # type: ignore
        kwargs["startupinfo"] = startupinfo

    try:
        return subprocess.Popen(
            args=full_command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            **kwargs,
        )
    except OSError as e:
        raise RcloneException("Failed to start rclone", str(e)) from e


def run_rclone_cmd(
    command: Sequence[Union[str, Path]],
    encoding: str = "utf-8",
    raise_errors: bool = True,
    stderr_listener: Optional[Callable[[str], None]] = None,
    stdin: Optional[bytes] = None,
) -> Tuple[int, str, str]:
    """Runs rclone with the given list of arguments and waits until it is completed.
    Paths should be placed after a "--" item, so that they are never interpreted as flags.
    The stderr_listener is called with every line of stderr while rclone is still running. It is not used if stdin,
    the data that is sent to rclone, is set.

    Returns:
        Tuple[int, str, str]: The exit code, stdout and stderr of rclone.
    """
    if stdin is not None:
        # without an encoding, as Windows would otherwise change the line endings of the data
        with start_rclone(command, stdin=subprocess.PIPE) as process:
            stdout, stderr = [
                output.decode(encoding) for output in process.communicate(stdin)
            ]
    else:
        with start_rclone(command, encoding=encoding) as process:
            if stderr_listener is None:
                stdout, stderr = process.communicate()
            else:
                stdout, stderr = _communicate_with_listener(process, stderr_listener)

    if process.returncode != 0 and raise_errors:
        command_str = " ".join(redact_command(command))
        raise RcloneException(
            f'Rclone "{command_str}" command failed', stderr, process.returncode
        )

    return process.returncode, stdout, stderr


def _communicate_with_listener(
    process: subprocess.Popen, stderr_listener: Callable[[str], None]
) -> Tuple[str, str]:
    """Like process.communicate(), but calls the listener with every line of stderr as soon as it is available."""
    assert process.stdout is not None and process.stderr is not None

    # read stdout at the same time, as rclone would block if the buffer of one of the pipes is full
    stdout: List[str] = []
    reader = threading.Thread(
        target=lambda pipe: stdout.append(pipe.read()),
        args=(process.stdout,),
        daemon=True,
    )
    reader.start()

    stderr: List[str] = []
    try:
        for line in process.stderr:
            stderr.append(line)
            stderr_listener(line)
        reader.join()
    except BaseException:
        # e.g. KeyboardInterrupt, do not leave rclone running in the background
        process.kill()
        raise

    return "".join(stdout), "".join(stderr)


def log_login_link(line: str) -> None:
    """Logs the link that rclone outputs when it waits for the user to log in using OAuth."""
    link = re.search(r"https?://\S+/auth\?state=\S+", line)
    if link:
        logger.info(
            f"Waiting for the login. If no browser opens, go to:\n{link.group()}"
        )


def stop_rclone(process: subprocess.Popen, timeout: float = 5) -> None:
    """Stops rclone and waits until it has ended. It gets some time to remove incomplete files, before it is killed."""
    try:
        process.terminate()
        # also reads the remaining output, as rclone would block if the buffer of the pipes is full
        process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        pass
    finally:
        # does nothing if rclone has already ended
        process.kill()
        process.wait()


def _stop_rclone_on_event(
    process: subprocess.Popen, stop_event: threading.Event, timeout: float = 5
) -> None:
    """Waits until rclone has ended and stops it if the event is set. The output has to be read by another thread."""
    while process.poll() is None:
        if stop_event.wait(0.1):
            process.terminate()
            try:
                process.wait(timeout)
            except subprocess.TimeoutExpired:
                process.kill()
            return


def shorten_filepath(in_path: Union[str, Path], max_length: int) -> str:
    in_path = str(in_path)

    if len(in_path) > max_length:
        if ":" in in_path:
            in_path = (
                in_path[in_path.index(":") + 1 :]
                if in_path.index(":") + 1 < len(in_path)
                else in_path[0 : in_path.index(":")]
            )
        return Path(in_path).name
    else:
        return in_path


# ---------------------------------------------------------------------------- #
#                          Progressbar related functions                       #
# ---------------------------------------------------------------------------- #


def rclone_progress(
    command: Sequence[Union[str, Path]],
    pbar_title: str,
    show_progress: bool = True,
    listener: Optional[Callable[[Dict], None]] = None,
    pbar: Optional[Progress] = None,
    stop_event: Optional[threading.Event] = None,
) -> Tuple[subprocess.Popen, List[str]]:
    total_progress_id = None
    subprocesses: Dict[str, TaskID] = {}
    errors: List[str] = []

    if stop_event is not None and stop_event.is_set():
        raise TransferStopped("The transfer was stopped before it was started")

    process = start_rclone(command)
    assert process.stderr is not None  # always captured by start_rclone

    if stop_event is not None:
        # a thread is used, so that it also works while rclone does not output anything
        threading.Thread(
            target=_stop_rclone_on_event, args=(process, stop_event), daemon=True
        ).start()

    if show_progress:
        if pbar is None:
            pbar = create_progress_bar()
        pbar.start()
        total_progress_id = pbar.add_task(pbar_title, total=None)
    else:
        pbar = None

    try:
        # rclone prints stats to stderr. each line is one update
        for line in iter(process.stderr.readline, b""):
            line = line.decode()

            valid, update_dict = extract_rclone_progress(line)

            if valid and update_dict is not None:
                if pbar is not None and total_progress_id is not None:
                    update_tasks(pbar, total_progress_id, update_dict, subprocesses)

                # call the listener
                if listener:
                    listener(update_dict)

                logger.debug(line)

            else:
                if update_dict is not None:
                    obj = update_dict.get("object", "")
                    msg = update_dict.get("msg", "<Error message missing>")
                    errors.append((obj + ": " if obj else "") + msg)
                    logger.warning(f"Rclone omitted an error: {update_dict}")
    except BaseException:
        # raised by the listener or a KeyboardInterrupt, do not leave rclone running in the background
        stop_rclone(process)
        if pbar is not None:
            pbar.stop()
        raise

    if pbar is not None and total_progress_id is not None:
        if process.wait() == 0:
            complete_task(total_progress_id, pbar)
            for _, task_id in subprocesses.items():
                # hide all subprocesses
                pbar.update(task_id=task_id, visible=False)
        pbar.stop()

    # if the event was set too late, the transfer is completed and there is no error
    if stop_event is not None and stop_event.is_set() and process.wait() != 0:
        raise TransferStopped("The transfer was stopped")

    return process, errors


def extract_rclone_progress(line: str) -> Tuple[bool, Union[Dict[str, Any], None]]:
    """Extracts and returns the progress updates from the rclone transfer operation.
    The returned Dictionary includes the original rclone stats output inside of "rclone_output".
    All file sizes and speeds are give in bytes.

    Args:
        line (str): One output line of the rclone transfer operation with the --use-json-log flag enabled.

    Returns:
        Tuple[bool, Union[Dict[str, Any], None]]: The retrieved update Dictionary or error message.
    """
    stats = None

    try:
        log_item: Dict = json.loads(line)
        level = log_item.get("level", None)
        if level != "info":
            if level in ("error", "critical"):
                # return error message
                return False, log_item
        else:
            # stats updates use the "info" level
            stats = log_item.get("stats", None)
    except ValueError:
        stats = None

    if stats is not None and stats.get("totalBytes", 0) > 0:
        # get the progress of the individual files
        tasks = []
        for t in stats.get("transferring", []):
            total = t.get("size", 0)
            sent = t.get("bytes", 0)
            tasks.append(
                {
                    # sometime not all the task information is available right from the start
                    "name": t.get("name", "N/A"),
                    "total": total,
                    "sent": sent,
                    "progress": sent / total if total != 0 else 0,
                    "transfer_speed": t.get("speed", 0),
                }
            )

        out = {
            "tasks": tasks,
            "total": stats["totalBytes"],
            "sent": stats["bytes"],
            "progress": (
                stats["bytes"] / stats["totalBytes"] if stats["totalBytes"] != 0 else 0
            ),
            "transfer_speed": stats["speed"],
            "rclone_output": stats,
        }

        return True, out
    else:
        return False, None


def create_progress_bar() -> Progress:
    pbar = Progress(
        TextColumn("[progress.description]{task.description}"),
        SpinnerColumn(),
        BarColumn(),
        TaskProgressColumn(),
        DownloadColumn(binary_units=True),
        TimeRemainingColumn(),
    )

    return pbar


def get_task(id: TaskID, progress: Progress) -> Task:
    """Returns the task with the specified TaskID.

    Args:
        id (TaskID): The id of the task.
        progress (Progress): The rich progress.

    Returns:
        Task: The task with the specified TaskID.

    Raises:
        KeyError: If there is no such task.
    """
    for task in progress.tasks:
        if task.id == id:
            return task

    raise KeyError(f"There is no task with the id {id}")


def complete_task(id: TaskID, progress: Progress):
    """Manually sets the progress of the task with the specified TaskID to 100%.

    Args:
        id (TaskID): The task that should be completed.
        progress (Progress): The rich progress.
    """

    task = get_task(id, progress)

    if task.total is None:
        # reset columns to hide file size (we don't know it)
        progress.columns = Progress.get_default_columns()

    total = task.total or 1
    progress.update(id, completed=total, total=total)


def update_tasks(
    pbar: Progress,
    total_progress: TaskID,
    update_dict: Dict[str, Any],
    subprocesses: Dict[str, TaskID],
):
    """Updates the total progress as well as all subprocesses (the individual files that are currently uploading).

    Args:
        pbar (Progress): The rich progress.
        total_progress (TaskID): The TaskID of the total progress.
        update_dict (Dict): The update dict generated by the _extract_rclone_progress function.
        subprocesses (Dict): A dictionary containing all the  subprocesses.
    """

    pbar.update(
        total_progress,
        completed=update_dict["sent"],
        total=update_dict["total"],
    )

    task_names = set()
    for task in update_dict["tasks"]:
        task_id = None

        task_name = task["name"]
        task_size = task["total"]
        task_sent = task["sent"]

        task_names.add(task_name)

        if task_name not in subprocesses:
            task_id = pbar.add_task(" ", visible=False)
            subprocesses[task_name] = task_id
        else:
            task_id = subprocesses[task_name]

        pbar.update(
            task_id,
            # set the description every time to reset the '├'
            description=f" ├─{task_name}",
            completed=task_sent,
            total=task_size,
            # hide subprocesses if we only upload a single file
            visible=len(subprocesses) > 1,
        )

    # make all processes invisible that are no longer provided by rclone (bc. their upload completed)
    missing = list(sorted(subprocesses.keys() - task_names))
    for missing_task_id in missing:
        pbar.update(subprocesses[missing_task_id], visible=False)

    # change symbol for the last visible process
    for task in reversed(pbar.tasks):
        if task.visible:
            pbar.update(task.id, description=task.description.replace("├", "└"))
            break
