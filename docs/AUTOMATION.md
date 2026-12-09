# Using irondome-cli in scripts and CI

`irondome-cli` is built to be driven by scripts: output is predictable, errors go to stderr, and exit codes are fixed.

> **Status:** not published to PyPI yet (it waits for the IronDome Python SDK to be published). Until then, install from a checkout: `pip install .`

## Credentials

| Variable | Used by | Notes |
|---|---|---|
| `IRONDOME_API_KEY` | `check`, `doctor` | Your email-check API key. Never pass it as an argument |
| `IRONDOME_APP_URL` | account commands | The IronDome app address (https, or http://localhost for development) |
| `IRONDOME_ACCOUNT_TOKEN` | account commands | Read-only token source for CI. `logout` never signs it out |

Prefer your CI system's secret store. To avoid even an environment variable, pipe the key on stdin:

```sh
printf '%s' "$KEY" | irondome-cli check --key-stdin someone@example.com
```

Do not use `--verbose` to debug credentials: it never disables redaction, so it will not show them either.

## Output

- Success data goes to **stdout**. Errors go to **stderr**.
- Add `--json` **before** the command: `irondome-cli --json check a@b.com`.
- Output never contains your API key or token. Error text also masks email addresses.

`check` (`--json`):

```json
{
  "detector_version": "...",
  "disposable": false,
  "email": "a@b.com",
  "provider": "gmail",
  "reason": "not_listed",
  "request_id": "...",
  "valid": true
}
```

A disposable address is still a **successful** check (exit 0). Read the `disposable` field to decide:

```sh
if [ "$(irondome-cli --json check "$EMAIL" | jq -r .disposable)" = "true" ]; then
  echo "disposable address" >&2; exit 1
fi
```

Errors with `--json` are written to stderr as `{"error": {"code": "INVALID_INPUT", "message": "..."}}`.

## Exit codes

| Code | Name | Meaning |
|---|---|---|
| 0 | OK | Success (including a disposable result) |
| 1 | UNEXPECTED | Something unexpected, or a failed `doctor` check without a more specific code |
| 2 | INVALID_INPUT | Bad email, bad option, or bad key id |
| 3 | MISSING_CREDENTIALS | No API key was found |
| 4 | AUTH_FAILURE | The key or login was rejected, or you are not logged in |
| 5 | API_FAILURE | The service could not be reached or failed |
| 6 | RATE_LIMITED | Rate limit or monthly quota reached |

These values are stable: scripts may depend on them.

## Cost and retries

- Each `check` is a billable request beyond the free allowance (500 per month at the time of writing).
- The CLI **never retries**: a retry could bill again. If you retry in a script, do it deliberately, and back off on exit code 6.
- `keys create` is also never retried. If it ends with "unknown whether the key was created", run `irondome-cli keys list` before trying again.

## Diagnosing a setup

`irondome-cli doctor` checks the CLI, Python, credentials, SDK and reachability. The report is safe to paste into an issue: it contains no keys, emails, usernames or paths.

```sh
irondome-cli doctor --offline   # skip the network check, e.g. in a locked-down CI job
irondome-cli --json doctor      # {"checks": [...], "ok": true}
```

`doctor` does not validate your key (that would need a billable request). A missing key is only a warning (it may arrive through `check --key-stdin`), so it does not fail the run. The exit code is 0 when nothing failed, otherwise the highest specific code among the failed checks (5 if the service is unreachable); a failed Python or SDK check exits 1.

## GitHub Actions example

```yaml
- name: Check signup address
  env:
    IRONDOME_API_KEY: ${{ secrets.IRONDOME_API_KEY }}
  run: |
    result=$(irondome-cli --json check "$EMAIL") || code=$?
    case "${code:-0}" in
      0) echo "$result" | jq -e '.disposable == false' ;;
      6) echo "rate limited; try later" >&2; exit 6 ;;
      *) exit "$code" ;;
    esac
```

Keep the secret in the repository or environment secrets, never in the workflow file.
