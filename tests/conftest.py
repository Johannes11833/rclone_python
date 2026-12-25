from pathlib import Path
import socket
import subprocess
import tempfile
import time
import uuid
import pytest
from rclone_python import rclone, utils


class TestSetup:
    def __init__(
        self,
        remote_name: str,
        remote_test_dir_rel: str,
        local_test_txt_file: str,
        tmp_local_file_size_mb: float = 1.2,
    ):
        self.remote_name: str = remote_name
        self.remote_test_data_dir: str = f"{remote_name}:{remote_test_dir_rel}"
        self.local_test_txt_file: Path = Path(local_test_txt_file)
        self.tmp_local_file_size_mb = tmp_local_file_size_mb


def wait_for_server(process: subprocess.Popen, port: int, log_file: Path):
    # wait until the server accepts connections
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline and process.poll() is None:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            return
        except OSError:
            time.sleep(0.05)

    raise RuntimeError(f"S3 test server failed to start:\n{log_file.read_text()}")


@pytest.fixture(scope="module")
def s3_test_server(tmp_path_factory):
    # starts a new, empty S3 server for every test file and yields the name of its remote.
    # a temporary rclone config is used, so the config of the user is not modified.
    remote_name = "test_server_s3"
    access_key, secret_key = "testaccesskey", "testsecretkey"

    tmp_dir = tmp_path_factory.mktemp("s3_test_server")
    data_dir = tmp_dir / "data"
    data_dir.mkdir()
    log_file = tmp_dir / "server.log"
    config_file = tmp_dir / "rclone.conf"

    # let the os choose a free port
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    config_file.write_text(
        f"[{remote_name}]\n"
        "type = s3\n"
        "provider = Rclone\n"
        f"access_key_id = {access_key}\n"
        f"secret_access_key = {secret_key}\n"
        f"endpoint = http://127.0.0.1:{port}\n"
        "region = us-east-1\n"
        # recommended by the rclone docs when using "rclone serve s3"
        "use_multipart_uploads = false\n"
    )

    with pytest.MonkeyPatch.context() as mp, open(log_file, "w") as log:
        mp.setenv("RCLONE_CONFIG", str(config_file))
        process = subprocess.Popen(
            ["rclone", "serve", "s3", str(data_dir)]
            + ["--addr", f"127.0.0.1:{port}"]
            + ["--auth-key", f"{access_key},{secret_key}"],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            wait_for_server(process, port, log_file)
            yield remote_name
        finally:
            process.terminate()
            process.wait(timeout=10)


@pytest.fixture(scope="module")
def default_test_setup(s3_test_server):
    return TestSetup(
        remote_name=s3_test_server,
        remote_test_dir_rel="testdir",
        local_test_txt_file="tests/data/lorem.txt",
    )


@pytest.fixture(scope="function")
def tmp_remote_folder(default_test_setup):
    # automatically removes this folder after a test function compted.
    # only the teardown is done, the folder is not created and the test should upload to that path.
    remote_relative_test_dir = (
        f"{default_test_setup.remote_test_data_dir}/{uuid.uuid4()}"
    )

    yield remote_relative_test_dir

    # TEARDOWN
    print(f"\nTeardown: deleting temp remote folder at {remote_relative_test_dir}")
    try:
        rclone.purge(remote_relative_test_dir)
    except utils.RcloneException:
        pass


@pytest.fixture(scope="function")
def tmp_local_folder():
    # create a local tmp folder that will be automatically removed.
    with tempfile.TemporaryDirectory() as path:
        print("created temporary directory:", path)
        yield Path(path)

    print("Teardown: removed local tmp folder")
