from rclone_python import rclone


def test_check_remote_existing(default_test_setup):
    assert rclone.check_remote_existing(default_test_setup.remote_name) is True
    assert rclone.check_remote_existing(default_test_setup.remote_name + ":") is True
    assert rclone.check_remote_existing("new_remote123") is False


def test_remote_names_with_spaces(tmp_path, monkeypatch):
    # use a temporary config, so the config of the user is not modified
    config_file = tmp_path / "rclone.conf"
    monkeypatch.setenv("RCLONE_CONFIG", str(config_file))

    config_file.touch()
    assert rclone.get_remotes() == []

    config_file.write_text("[my box]\ntype = local\n\n[other]\ntype = local\n")
    assert sorted(rclone.get_remotes()) == ["my box:", "other:"]
    assert rclone.check_remote_existing("my box") is True
    assert rclone.check_remote_existing("my box:") is True
    assert rclone.check_remote_existing("box") is False
