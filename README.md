# rclone-python ☁️

[![PyPI version](https://badge.fury.io/py/rclone-python.svg)](https://badge.fury.io/py/rclone-python)
[![Tests](https://github.com/Johannes11833/rclone_python/actions/workflows/run_tests.yml/badge.svg?branch=master)](https://github.com/Johannes11833/rclone_python/actions/workflows/run_tests.yml)
[![Docs](https://img.shields.io/badge/Docs-API_reference-blue.svg)](https://johannes11833.github.io/rclone_python/)
[![MIT License](https://img.shields.io/badge/License-MIT-green.svg)](https://choosealicense.com/licenses/mit/)

Use [rclone](https://rclone.org/) from Python: copy, sync and manage files on more than 70 cloud storage providers, with live progress for every file.

![Copying several files with a progress bar for each of them](https://raw.githubusercontent.com/Johannes11833/rclone_python/master/demo/demo.gif)

## Features ⚒️

- **Transfer files** between your computer and any remote: copy, move and sync
- **Follow the progress** with the built-in progress bars, your own [rich](https://rich.readthedocs.io/en/stable/progress.html) progress bar or a callback
- **Manage files**: list, read, delete, compare and hash them, or create public links
- **Manage remotes**: create new ones and list the existing ones
- **Use any rclone flag** through the `args` parameter

## Installation 💾

1. [Install rclone](https://rclone.org/install/).
2. Install this package:

```shell
pip install rclone-python
```

## Quick start 🚀

```python
from rclone_python import rclone
from rclone_python.remote_types import RemoteTypes

# connect to OneDrive, this opens the browser to log in
rclone.create_remote("onedrive", RemoteTypes.onedrive)

# upload a folder and show the progress
rclone.copy("data", "onedrive:data")

# list the uploaded files
for file in rclone.ls("onedrive:data", files_only=True):
    print(file["Path"], file["Size"])
```

Remotes that you have already set up with `rclone config` can be used right away.
Paths on a remote are written as `remote_name:path`, all other paths are local.

## Overview

All parameters are described in the [API reference](https://johannes11833.github.io/rclone_python/).

| Function | Description |
|---|---|
| **Transfer files** | |
| `copy(in_path, out_path)` | Copy a file or the contents of a folder into a folder |
| `copyto(in_path, out_path)` | Like `copy`, but a single file can be renamed |
| `move(in_path, out_path)` | Move a file or the contents of a folder into a folder |
| `moveto(in_path, out_path)` | Like `move`, but a single file can be renamed |
| `sync(src_path, dest_path)` | Make the destination identical to the source. **Deletes** other files in the destination |
| **Manage files** | |
| `ls(path)` | List files and folders with their properties |
| `tree(path)` | Show the contents of a folder as a tree |
| `cat(path)` | Read the contents of a file |
| `size(path)` | Get the total size and number of files |
| `mkdir(path)` | Create a folder |
| `delete(path)` | Delete a file or all files in a folder, but keep the folders |
| `purge(path)` | Delete a folder and everything in it |
| `link(path)` | Create or remove a public link |
| `hash(hash, path)` | Generate or validate hashes |
| `check(source, dest)` | Compare the files of two folders |
| **Remotes** | |
| `create_remote(remote_name, remote_type)` | Create a new remote |
| `get_remotes()` | List all remotes |
| `check_remote_existing(remote_name)` | Check if a remote exists |
| `about(path)` | Get the used and available storage |
| **rclone and settings** | |
| `is_installed()` | Check if rclone is installed |
| `version()` | Get the rclone version and check for updates |
| `set_config_file(config_file)` | Use a different rclone config file |
| `set_executable_file(executable_file)` | Use a different rclone executable |
| `set_log_level(level)` | Change the log level |

## Examples 💡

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

### Copy with additional flags

All [flags of rclone](https://rclone.org/flags/) can be passed using `args`. This works for most functions.

```python
from rclone_python import rclone

rclone.copy(
    "onedrive:data",
    "data",
    ignore_existing=True,
    args=["--transfers 8", "--bwlimit 10M", '--exclude "*.tmp"'],
)
```

### Use the progress in your own application

The `listener` is called with every update, for example to show the progress in a GUI or on a website.

```python
from rclone_python import rclone


def on_update(update):
    print(f"Total: {update['progress']:.0%}")

    for file in update["tasks"]:
        print(f"  {file['name']}: {file['progress']:.0%}")


rclone.copy("data", "onedrive:data", listener=on_update, show_progress=False)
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
from rclone_python.utils import RcloneException

try:
    rclone.copy("does_not_exist", "onedrive:data")
except RcloneException as e:
    print(e.description)
    print(e.error_msg)  # the error message of rclone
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

## Security: untrusted input 🔒

Paths are passed to rclone as they are and are not interpreted by a shell. However, rclone itself has features that can start other programs.
When handling input from untrusted users:

- **Choose the remote yourself** and only use the input for the path after it, e.g. `f"my_remote:{user_path}"`. rclone allows settings inside of a remote, some of which start programs (e.g. `:sftp,ssh="some_program":`).
- **Never use the input for `args`** or as an option of `create_remote`, as some of them start programs as well (e.g. `--password-command`).

Found a vulnerability? Please [report it privately](https://github.com/Johannes11833/rclone_python/security/advisories/new).

## Contributing 🤝

Issues and pull requests are welcome! To run the tests, you only need rclone and pytest:

```shell
pip install -r requirements.txt pytest black
pytest
black .
```

Please start the title of your pull request with a [prefix](https://www.conventionalcommits.org/) like `fix:` or `feat:`, as it is used for the [changelog](https://github.com/Johannes11833/rclone_python/blob/master/CHANGELOG.md).

## Star History

[![Star History Chart](https://api.star-history.com/svg?repos=Johannes11833/rclone_python&type=Date)](https://star-history.com/#Johannes11833/rclone_python&Date)
