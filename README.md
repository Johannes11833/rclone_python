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

1. [Install rclone](https://rclone.org/install/). This package targets the latest version.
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
| `stat(path)` | Get the properties of a single file or folder |
| `exists(path)` | Check if a file or folder exists |
| `tree(path)` | Show the contents of a folder as a tree |
| `cat(path)` | Read the contents of a file |
| `rcat(path, content)` | Write text or bytes to a file |
| `size(path)` | Get the total size and number of files |
| `mkdir(path)` | Create a folder |
| `delete(path)` | Delete a file or all files in a folder, but keep the folders |
| `rmdir(path)` | Delete an empty folder |
| `rmdirs(path)` | Delete all empty folders in a folder |
| `purge(path)` | Delete a folder and everything in it |
| `link(path)` | Create or remove a public link |
| `hash(hash, path)` | Generate or validate hashes |
| `check(source, dest)` | Compare the files of two folders |
| **Remotes** | |
| `create_remote(remote_name, remote_type)` | Create a new remote |
| `update_remote(remote_name)` | Change options of a remote |
| `delete_remote(remote_name)` | Delete a remote from the config, but keep its files |
| `get_remote_config(remote_name)` | Get the type and options of a remote |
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

More examples are in the [docs](https://johannes11833.github.io/rclone_python/rclone_python.html#examples), e.g. how to create remotes, customize the progress bar and handle errors.

## Security: untrusted input 🔒

Paths are passed to rclone as they are and are not interpreted by a shell. However, rclone itself has features that can start other programs.
When handling input from untrusted users:

- **Choose the remote yourself** and only use the input for the path after it, e.g. `f"my_remote:{user_path}"`. rclone allows settings inside of a remote, some of which start programs (e.g. `:sftp,ssh="some_program":`).
- **Never use the input for `args`** or as an option of `create_remote` or `update_remote`, as some of them start programs as well (e.g. `--password-command`).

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
