"""Use a cached Redis image on an internal Docker bridge. Never publish a port."""
from contextlib import ExitStack
import os
import subprocess
import time
from uuid import uuid4

IMAGE = "redis@sha256:858f009f9709ce576febc734aa78b8f6d624b82571f9ddb6bda4377c833b3499"


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=30).strip()


def exercise():
    context = docker("context", "show")
    endpoint = docker("context", "inspect", context, "--format", "{{.Endpoints.docker.Host}}")
    if os.getenv("DOCKER_HOST") or not endpoint.startswith("unix://"):
        raise SystemExit("Select a local Docker socket context with DOCKER_HOST unset.")
    docker("image", "inspect", IMAGE, "--format", "{{.Id}}")
    token = uuid4().hex
    label = "service-test=" + token
    with ExitStack() as cleanup:
        network = docker("network", "create", "--internal", "--label", label, "ci-" + token)
        cleanup.callback(docker, "network", "rm", network)

        def start(*args):
            cid = docker("create", "--pull=never", "--label", label, "--network", network,
                         "--tmpfs", "/data", *args)
            cleanup.callback(docker, "rm", "-fv", cid)
            docker("start", cid)
            return cid

        server = start("--network-alias", "cache", IMAGE, "redis-server", "--save", "")
        client = start(IMAGE, "sleep", "120")
        if docker("port", server):
            raise RuntimeError("unexpected host port")
        for _ in range(30):
            try:
                if docker("exec", server, "redis-cli", "ping") == "PONG":
                    break
            except subprocess.CalledProcessError:
                pass
            time.sleep(0.2)
        else:
            raise RuntimeError("Redis did not start")
        probe = ["docker", "exec", client, "redis-cli", "-e", "-h"]
        wrong = subprocess.run(probe + ["127.0.0.1", "ping"], text=True,
                               capture_output=True, timeout=10)
        if not wrong.returncode or "Connection refused" not in wrong.stderr:
            raise RuntimeError("expected a refused client loopback connection")
        def redis(*args):
            return docker("exec", client, "redis-cli", "-e", "--raw", "-h", "cache", *args)
        if redis("ping") != "PONG" or redis("set", "sample", "17") != "OK" or redis("get", "sample") != "17":
            raise RuntimeError("service round trip failed")
        print("Client loopback refused. cache:6379 returned 17. No published ports.")
    if (docker("ps", "-aq", "--filter", "label=" + label)
            or docker("network", "ls", "-q", "--filter", "label=" + label)):
        raise RuntimeError("fixture remains")
    print("Containers and network removed.")


if __name__ == "__main__":
    exercise()
