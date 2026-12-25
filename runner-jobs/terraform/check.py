"""Check a Terraform job offline with an empty local state and no provider downloads."""

import json
import os
from pathlib import Path
import subprocess
import tempfile


def check(root):
    # Do not inherit a backend, credentials, CLI arguments or user configuration.
    env = dict(PATH=os.environ["PATH"], HOME=str(root), CHECKPOINT_DISABLE="1",
               TF_IN_AUTOMATION="1", TF_INPUT="0")

    def tf(*args, expected=0):
        p = subprocess.run([os.environ.get("TERRAFORM_BIN", "terraform"), *args], cwd=root, env=env, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if p.returncode != expected:
            raise RuntimeError(f"{args}: exit {p.returncode}, wanted {expected}\n{p.stdout}{p.stderr}")
        return p.stdout if expected != 1 else p.stdout + p.stderr

    main = root / "main.tf"
    main.write_text('terraform { required_version = ">= 1.7.0" }\n')
    tf("init", "-backend=false")
    tf("validate")
    tf("plan", "-detailed-exitcode", "-no-color")
    print("empty configuration: 0")

    main.write_text(main.read_text() + '''
variable "replicas" {
  type = number
  validation {
    condition     = contains([1, 2], var.replicas)
    error_message = "Use one or two replicas."
  }
}

resource "terraform_data" "preview" {
  input = var.replicas
}
''')
    tf("fmt", "-check")
    tf("validate")
    plan = ("plan", "-no-color", "-detailed-exitcode")
    tf(*plan, "-var=replicas=2", "-out=preview.plan", expected=2)
    changes = json.loads(tf("show", "-json", "preview.plan"))["resource_changes"]
    if len(changes) != 1 or changes[0]["address"] != "terraform_data.preview":
        raise RuntimeError("unexpected resource list")
    change = changes[0]["change"]
    if change["actions"] != ["create"] or change["after"]["input"] != 2:
        raise RuntimeError("wrong action or replica count")
    print("planned one create with input 2: 2")
    error = tf(*plan, "-var=replicas=3", expected=1)
    if "Use one or two replicas." not in error:
        raise RuntimeError(error)
    print("invalid input rejected: 1")
    main.write_text('output "bad" { value = var.missing }\n')
    result = json.loads(tf("validate", "-json", expected=1))
    if result["valid"] or not result["error_count"]:
        raise RuntimeError("invalid reference accepted")
    print("undeclared reference rejected at validation")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder).resolve())
