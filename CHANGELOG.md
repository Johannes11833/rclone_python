# Changelog

## [0.1.30](https://github.com/Johannes11833/rclone_python/compare/v0.1.29...v0.1.30) (2027-01-01)


### Features

* add stop_event to stop a transfer ([#96](https://github.com/Johannes11833/rclone_python/issues/96)) ([350f631](https://github.com/Johannes11833/rclone_python/commit/350f63119c801685bebaf26399817043f88f77cd))
* add the exit code to RcloneException ([#99](https://github.com/Johannes11833/rclone_python/issues/99)) ([866f783](https://github.com/Johannes11833/rclone_python/commit/866f783f968f5053cdeda92503f0bc9027415fc0))

## [0.1.29](https://github.com/Johannes11833/rclone_python/compare/v0.1.28...v0.1.29) (2026-12-30)


### Features

* add rcat to write text or bytes to a file ([#95](https://github.com/Johannes11833/rclone_python/issues/95)) ([e05c127](https://github.com/Johannes11833/rclone_python/commit/e05c127a6ff8a3bbc2776c882f8bf15ee7d9a61a))
* add rmdir and rmdirs ([#94](https://github.com/Johannes11833/rclone_python/issues/94)) ([0aa2460](https://github.com/Johannes11833/rclone_python/commit/0aa2460b96fa3b65ecdcc8025e5fe41646276f47))
* read, update and delete remotes ([#91](https://github.com/Johannes11833/rclone_python/issues/91)) ([42ba8ed](https://github.com/Johannes11833/rclone_python/commit/42ba8ed26d00851562f010ebda97cc48a4e6614e))


### Bug Fixes

* support remote names with spaces in get_remotes ([#92](https://github.com/Johannes11833/rclone_python/issues/92)) ([5f4bab0](https://github.com/Johannes11833/rclone_python/commit/5f4bab0c52e96596cb75090bd93fe7a46a7ca0d7))

## [0.1.28](https://github.com/Johannes11833/rclone_python/compare/v0.1.27...v0.1.28) (2026-12-25)


### Features

* complete type hints and improve the docstrings ([#86](https://github.com/Johannes11833/rclone_python/issues/86)) ([c15ca8b](https://github.com/Johannes11833/rclone_python/commit/c15ca8b49bfbf276fd604b11adc2c801f6bb3f5b))

## [0.1.27](https://github.com/Johannes11833/rclone_python/compare/v0.1.26...v0.1.27) (2026-12-25)


### Bug Fixes

* run rclone without a shell ([5895da6](https://github.com/Johannes11833/rclone_python/commit/5895da63ebe00229ff71a7a5f6e9c7d94eb03b5c))

## [0.1.26](https://github.com/Johannes11833/rclone_python/compare/v0.1.25...v0.1.26) (2026-12-23)


### Features

* **rclone:** add bool type to function prototypes ([#77](https://github.com/Johannes11833/rclone_python/issues/77)) ([459f396](https://github.com/Johannes11833/rclone_python/commit/459f3967c4159b1b4972122e4d8b22577b179900))


### Bug Fixes

* always apply the config file set by set_config_file ([#80](https://github.com/Johannes11833/rclone_python/issues/80)) ([ebb9331](https://github.com/Johannes11833/rclone_python/commit/ebb93315a7dc75171cbc26bc7e4702803bdb5490))
* quote the executable and config paths ([#79](https://github.com/Johannes11833/rclone_python/issues/79)) ([3bac33e](https://github.com/Johannes11833/rclone_python/commit/3bac33ef6394cfd1487a95b86eadc1a83ecd33b3))
* use configured executable during file transfer operations ([#76](https://github.com/Johannes11833/rclone_python/issues/76)) ([1b79c7f](https://github.com/Johannes11833/rclone_python/commit/1b79c7f4e2c6928bead791b60393138db6eff9e2))
