from subprocess import check_output


def get_version():
    stdout = check_output(["rclone", "version"], encoding="utf8")

    return stdout.split("\n")[0].replace("rclone ", "")
