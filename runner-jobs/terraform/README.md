# Will the runner pass a Terraform plan that proposes changes?

Run from the repository root with Python 3.10+ and Terraform 1.7+ on your PATH. With a version manager, set `TERRAFORM_BIN` to the absolute path of the installed executable. The check uses a temporary home directory.

```bash
python3 -B runner-jobs/terraform/check.py
```

The script runs [init with the backend disabled and validate](https://developer.hashicorp.com/terraform/cli/commands/validate) in a new directory. It uses the built-in `terraform_data` resource, local state and synthetic inputs. It passes no cloud credentials, downloads no provider and never applies a plan.

- An empty configuration returns 0.
- One proposed create returns 2. The check reads the saved plan as JSON and requires exactly one create at `terraform_data.preview` with input 2.
- A replica count of 3 passes static validation but fails planning with exit 1.
- An undeclared variable fails validation.

## Move a trusted check

On a private branch controlled by your team, keep the same checkout, Terraform version, provider lockfile, settings and action commit pins. Change only `runs-on` to `floo-2vcpu-ubuntu-2404` after [connecting the repository](https://getfloo.com/docs/cli/runners). Keep the original required check until both agree on the same revision. If using [setup-terraform](https://github.com/hashicorp/setup-terraform), use the native binary with `terraform_wrapper: false` for this local replay.

Handle [detailed exit codes](https://developer.hashicorp.com/terraform/cli/commands/plan#detailed-exitcode) explicitly in a shell step with error checking enabled. A proposed change can pass a plan check. It grants no approval to apply.

```bash
result=0
terraform plan -input=false -detailed-exitcode || result=$?
case "$result" in
  0) echo "No changes" ;;
  2) echo "Review changes" ;;
  *) exit "$result" ;;
esac
```

A real plan can read state, lock the backend, query providers and expose sensitive output. Use a separate trusted job with protected logs, narrowly scoped state and lock access and read-only resource permissions. Keep credentials away from untrusted code. Never publish a saved plan. Check private network reachability before switching. Restore the previous runner label on a new commit if provider access or the proposed actions differ.
