"""Observe a stopped, disposable container and clean up its named volume."""

import os
import subprocess
import uuid


def docker(*args):
    return subprocess.run(["docker", *args], check=True, text=True,
                          stdout=subprocess.PIPE, timeout=30).stdout.strip()


def main():
    if os.getenv("DOCKER_HOST"):
        raise SystemExit("Use a local Docker context without a DOCKER_HOST override.")
    ctx = docker("context", "show")
    endpoint = docker("context", "inspect", ctx, "--format", '{{(index .Endpoints "docker").Host}}')
    if not endpoint.startswith("unix:///"):
        raise SystemExit("This example requires a local Unix socket.")

    def call(*args):
        return docker("--context", ctx, *args)

    image = call("image", "inspect", "alpine:3.22", "--format", "{{.Id}}")
    name = "job-check-" + uuid.uuid4().hex
    owner = "example.job-check=" + name
    print("trial:", name, flush=True)

    def remaining():
        # Scope every lookup to the unique label, including after an interrupted command.
        containers = call("container", "ls", "-a", "--filter", "label=" + owner,
                          "--format", "{{.Names}}").splitlines()
        volumes = call("volume", "ls", "--filter", "label=" + owner,
                       "--format", "{{.Name}}").splitlines()
        if set(containers + volumes) - {name}:
            raise RuntimeError("unexpected resource with the trial label")
        return bool(containers), bool(volumes)

    def require(expected):
        if remaining() != expected:
            raise RuntimeError(f"unexpected container or volume state for {name}")

    require((False, False))
    try:
        call("volume", "create", "--label", owner, name)
        require((False, True))
        call("run", "--detach", "--pull=never", "--name", name, "--label", owner,
             "--network", "none", "--cap-drop", "ALL", "--read-only", "--init",
             "--security-opt", "no-new-privileges", "--user", "65534:65534",
             "--memory", "32m", "--pids-limit", "12", "--mount",
             f"type=volume,src={name},dst=/sample,readonly,volume-nocopy",
             "--entrypoint", "/bin/sleep", image, "45")
        if call("inspect", "--type", "container", "--format", "{{.State.Running}}", name) != "true":
            raise RuntimeError("trial did not start")
        call("stop", "--time", "3", name)
        if call("inspect", "--type", "container", "--format", "{{.State.Status}}", name) != "exited":
            raise RuntimeError("trial did not stop")
        require((True, True))
        call("container", "rm", "-v", name)
        require((False, True))
        print("container removed, named volume still present")
    finally:
        container, volume = remaining()
        if container:
            call("container", "rm", "-f", name)
        if volume:
            call("volume", "rm", name)
        require((False, False))
        print("trial containers=0 volumes=0")


if __name__ == "__main__":
    main()
