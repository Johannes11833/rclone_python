API reference of [rclone-python](https://github.com/Johannes11833/rclone_python), a Python wrapper for [rclone](https://rclone.org/).

```shell
pip install rclone-python
```

```python
from rclone_python import rclone

rclone.copy("data", "onedrive:data")
```

Paths on a remote are written as `remote_name:path`, all other paths are local.

## Functions

All functions are part of `rclone_python.rclone`.

| Topic | Functions |
|---|---|
| **Transfer files** | [`copy`](rclone_python/rclone.html#copy), [`copyto`](rclone_python/rclone.html#copyto), [`move`](rclone_python/rclone.html#move), [`moveto`](rclone_python/rclone.html#moveto), [`sync`](rclone_python/rclone.html#sync) |
| **Manage files** | [`ls`](rclone_python/rclone.html#ls), [`stat`](rclone_python/rclone.html#stat), [`exists`](rclone_python/rclone.html#exists), [`tree`](rclone_python/rclone.html#tree), [`cat`](rclone_python/rclone.html#cat), [`rcat`](rclone_python/rclone.html#rcat), [`size`](rclone_python/rclone.html#size), [`mkdir`](rclone_python/rclone.html#mkdir), [`delete`](rclone_python/rclone.html#delete), [`rmdir`](rclone_python/rclone.html#rmdir), [`rmdirs`](rclone_python/rclone.html#rmdirs), [`purge`](rclone_python/rclone.html#purge), [`link`](rclone_python/rclone.html#link), [`hash`](rclone_python/rclone.html#hash), [`check`](rclone_python/rclone.html#check) |
| **Remotes** | [`create_remote`](rclone_python/rclone.html#create_remote), [`update_remote`](rclone_python/rclone.html#update_remote), [`delete_remote`](rclone_python/rclone.html#delete_remote), [`get_remote_config`](rclone_python/rclone.html#get_remote_config), [`get_remotes`](rclone_python/rclone.html#get_remotes), [`check_remote_existing`](rclone_python/rclone.html#check_remote_existing), [`about`](rclone_python/rclone.html#about) |
| **rclone and settings** | [`is_installed`](rclone_python/rclone.html#is_installed), [`version`](rclone_python/rclone.html#version), [`set_config_file`](rclone_python/rclone.html#set_config_file), [`set_executable_file`](rclone_python/rclone.html#set_executable_file), [`set_log_level`](rclone_python/rclone.html#set_log_level) |

## Types and errors

- [`RemoteTypes`](rclone_python/remote_types.html#RemoteTypes): the storage providers for `create_remote`
- [`HashTypes`](rclone_python/hash_types.html#HashTypes): the algorithms for `hash`
- [`RcloneException`](rclone_python/utils.html#RcloneException): raised when a rclone command fails
- [`ExitCode`](rclone_python/utils.html#ExitCode): the reason why a command failed, for `RcloneException.exit_code`
- [`TransferStopped`](rclone_python/utils.html#TransferStopped): raised when a transfer was stopped using the `stop_event`

## Examples

### Create a remote

Options of the provider can be passed as additional arguments. Their names are listed in the [rclone docs](https://rclone.org/overview/) of each provider.

```python
from rclone_python import rclone
from rclone_python.remote_types import RemoteTypes

rclone.create_remote(
    "my_s3",
    RemoteTypes.s3,
    provider="AWS",
    region="eu-central-1",
    access_key_id="YOUR_ACCESS_KEY",
    secret_access_key="YOUR_SECRET_KEY",
)
```

Many providers, like OneDrive or Google Drive, also support your own `client_id` and `client_secret`.

### Change or delete a remote

```python
from rclone_python import rclone

# only the given options are changed
rclone.update_remote("my_s3", region="eu-west-1")

# contains credentials, so do not log or share it
config = rclone.get_remote_config("my_s3")
print(config["region"])

# only removes the remote from the config, its files are kept
rclone.delete_remote("my_s3")
```

### Customize the progress bar

All transfer functions accept your own rich progress bar with the [columns](https://rich.readthedocs.io/en/stable/progress.html#columns) of your choice.

```python
from rclone_python import rclone
from rich.progress import (
    BarColumn,
    Progress,
    TaskProgressColumn,
    TextColumn,
    TransferSpeedColumn,
)

pbar = Progress(
    TextColumn("[progress.description]{task.description}"),
    BarColumn(),
    TaskProgressColumn(),
    TransferSpeedColumn(),
)

rclone.copy("data", "onedrive:data", pbar=pbar)
```

```console
Copying data to onedrive:data ━━━━━━╸━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  17% 11.2 MB/s
 ├─video1.mp4                 ━━━━━━━━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━  38% 4.2 MB/s
 ├─video2.mp4                 ━╸━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━   5% 3.6 MB/s
 └─another.mp4                ━╸━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━   4% 3.4 MB/s
```

### Stop a transfer

All transfer functions accept a `stop_event`. Set it from another thread to stop rclone, e.g. when a button is clicked.

```python
import threading
from rclone_python import rclone
from rclone_python.utils import TransferStopped

stop_event = threading.Event()

# stop after 10 seconds
threading.Timer(10, stop_event.set).start()

try:
    rclone.copy("data", "onedrive:data", stop_event=stop_event)
except TransferStopped:
    print("The transfer was stopped")
```

Files that are already transferred are kept. With `move`, files that were not completely transferred stay in the source. On Windows, incomplete files can remain in the destination.

### Compare two folders

```python
from rclone_python import rclone

matching, files = rclone.check("data", "onedrive:data")
```

`matching` is `True` if all files are identical. `files` contains a symbol and the path of every file, e.g. `[("=", "video1.mp4"), ("*", "video2.mp4")]`:

| Symbol | Meaning |
|---|---|
| `=` | Identical |
| `*` | Different |
| `+` | Only in the source |
| `-` | Only in the destination |
| `!` | Could not be read or hashed |

### Generate hashes

```python
from rclone_python import rclone
from rclone_python.hash_types import HashTypes

# a dictionary with the hash of every file, or only the hash if there is just one file
hashes = rclone.hash(HashTypes.sha1, "onedrive:data")
```

### Handle errors

```python
from rclone_python import rclone
from rclone_python.utils import ExitCode, RcloneException

try:
    rclone.copy("does_not_exist", "onedrive:data")
except RcloneException as e:
    print(e.description)
    print(e.error_msg)  # the error message of rclone
    if e.exit_code == ExitCode.DIR_NOT_FOUND:
        print("The folder does not exist")
```

### Change the settings

```python
import logging
from rclone_python import rclone

# use a different config file for all following commands
rclone.set_config_file("my_rclone.conf")

# use a specific rclone executable instead of the installed one
rclone.set_executable_file("/opt/rclone/rclone")

# also log the executed commands and the raw progress of rclone
rclone.set_log_level(logging.DEBUG)
```

## More

- [Examples for additional flags and progress updates](https://github.com/Johannes11833/rclone_python#examples-)
- [Handling untrusted input](https://github.com/Johannes11833/rclone_python#security-untrusted-input-)
- [Changelog](https://github.com/Johannes11833/rclone_python/blob/master/CHANGELOG.md)
- [Flags of rclone](https://rclone.org/flags/) for the `args` parameter
