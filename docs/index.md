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
| **Manage files** | [`ls`](rclone_python/rclone.html#ls), [`tree`](rclone_python/rclone.html#tree), [`cat`](rclone_python/rclone.html#cat), [`size`](rclone_python/rclone.html#size), [`mkdir`](rclone_python/rclone.html#mkdir), [`delete`](rclone_python/rclone.html#delete), [`purge`](rclone_python/rclone.html#purge), [`link`](rclone_python/rclone.html#link), [`hash`](rclone_python/rclone.html#hash), [`check`](rclone_python/rclone.html#check) |
| **Remotes** | [`create_remote`](rclone_python/rclone.html#create_remote), [`get_remotes`](rclone_python/rclone.html#get_remotes), [`check_remote_existing`](rclone_python/rclone.html#check_remote_existing), [`about`](rclone_python/rclone.html#about) |
| **rclone and settings** | [`is_installed`](rclone_python/rclone.html#is_installed), [`version`](rclone_python/rclone.html#version), [`set_config_file`](rclone_python/rclone.html#set_config_file), [`set_executable_file`](rclone_python/rclone.html#set_executable_file), [`set_log_level`](rclone_python/rclone.html#set_log_level) |

## Types and errors

- [`RemoteTypes`](rclone_python/remote_types.html#RemoteTypes): the storage providers for `create_remote`
- [`HashTypes`](rclone_python/hash_types.html#HashTypes): the algorithms for `hash`
- [`RcloneException`](rclone_python/utils.html#RcloneException): raised when a rclone command fails

## More

- [Examples](https://github.com/Johannes11833/rclone_python#examples-)
- [Handling untrusted input](https://github.com/Johannes11833/rclone_python#security-untrusted-input-)
- [Changelog](https://github.com/Johannes11833/rclone_python/blob/master/CHANGELOG.md)
- [Flags of rclone](https://rclone.org/flags/) for the `args` parameter
