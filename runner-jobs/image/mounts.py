"""Compare a cached layer with a re-executed step on a local BuildKit builder."""
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import uuid


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


def local_builder():
    if os.getenv("DOCKER_HOST"):
        raise SystemExit("Select a local Docker context without DOCKER_HOST.")
    name = docker("context", "show")
    endpoint = docker("context", "inspect", name, "--format", "{{.Endpoints.docker.Host}}")
    if not endpoint.startswith(("unix://", "npipe://")):
        raise SystemExit("Use a local Docker engine.")
    host = docker("version", "--format", "{{.Server.Os}}/{{.Server.Arch}}")
    image = docker("image", "inspect", "alpine:3.22", "--format", "{{.Os}}/{{.Architecture}}")
    if host != image or host not in ("linux/amd64", "linux/arm64"):
        raise SystemExit("Use a local alpine:3.22 matching the Linux Docker engine.")
    return name, host


def build(builder, context, dest, mount, lock, trial):
    name, platform = builder
    (context / "lock").write_bytes((lock.replace(" ", "\n") + "\n").encode())
    (context / "Dockerfile").write_text(f"""FROM alpine:3.22 AS install
COPY install.sh /install.sh
COPY source /source
COPY lock /lock
ENV TRIAL={trial}
RUN --mount=type=cache,id={mount},target=/cache ["sh", "/install.sh"]
FROM scratch
COPY --from=install /output /receipt /
""")
    subprocess.run(["docker", "buildx", "build", "--builder", name, "--platform", platform,
                    "--pull=false", "--network=none",
                    "--progress=quiet", "--output", f"type=local,dest={dest}", str(context)],
                   check=True)
    token, count = (dest / "receipt").read_text().split()
    return token, int(count), (dest / "output").read_bytes()


def verify(first, repeat, warm, fresh, stale):
    if first != repeat or first[1:] != (0, b"A"):
        raise ValueError("expected the first layer to be reused unchanged")
    if len({first[0], warm[0], fresh[0], stale[0]}) != 4:
        raise ValueError("changed trials must execute again")
    if warm[1:] != (1, b"AB") or fresh[1:] != (0, b"AB"):
        raise ValueError("expected one warm reuse, zero fresh and identical output")
    if stale[1:] != (1, b"CB"):
        raise ValueError("replace stale A and keep B")


def main():
    builder = local_builder()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        ctx = root / "inputs"
        source = ctx / "source"
        source.mkdir(parents=True)
        for key in ("a", "b"):
            (source / key).write_bytes(key.upper().encode())
        shutil.copyfile(Path(__file__).with_name("install.sh"), ctx / "install.sh")
        nonce = uuid.uuid4().hex
        # Keep the first three builds identical except for the lock change.
        first = build(builder, ctx, root / "first", nonce, "a", nonce)
        repeat = build(builder, ctx, root / "repeat", nonce, "a", nonce)
        warm = build(builder, ctx, root / "warm", nonce, "a b", nonce)
        # Force execution on the same inputs with a distinct, empty cache.
        fresh = build(builder, ctx, root / "fresh", nonce + "-new", "a b", nonce + "-new")
        # Change the source bytes behind one key in the original warm mount.
        (source / "a").write_bytes(b"C")
        stale = build(builder, ctx, root / "stale", nonce, "a b", nonce)
        verify(first, repeat, warm, fresh, stale)
        print("unchanged: layer reused")
        print("changed: same mount reused 1 file, fresh mount reused 0")
        print("both outputs: AB")
        print("stale A replaced, B reused: CB")


if __name__ == "__main__":
    main()
