# Static security analysis (DR-0042)

**Date:** 2026-12-18. **Where:** WSL 2 Ubuntu 26.04, a clone of this branch. **Base:** b47231b.

## Scanners

| Scanner | Version | What it read |
|---|---|---|
| ruff `S` rules (flake8-bandit) | the locked ruff | the whole repository |
| Bandit | 1.9.4 | `src`, `scripts` |
| Semgrep | 1.190.0, metrics off | 612 files at the base, 626 after; packs `p/python`, `p/security-audit`, `p/secrets`, `p/typescript`, `p/github-actions` |
| zizmor | 1.33.1, offline audits | `.github/workflows`, default and auditor personas |
| pip-audit | 2.10.1, `--strict` | 91 locked Python packages, all groups and extras |
| npm audit | npm 11.21.3 | the root tree (Promptfoo) and `labelling-ui` |

Each ran through `uvx` with the tool's own version pinned (its dependencies resolve at run time), so none was added to the project. The first pass audited only the labelling page's npm tree and ran pip-audit without `--strict`; the review caught both, and the after results cover the root tree and fail on any package that can't be audited.

## Before

- [`before/ruff-S-src-scripts.txt`](before/ruff-S-src-scripts.txt): 24 hits in `src` and `scripts`.
- [`before/ruff-S-statistics.txt`](before/ruff-S-statistics.txt): counts for the whole repository, mostly test asserts.
- [`before/bandit.txt`](before/bandit.txt): 25 low, 1 medium (`B310`, the dynamic `urlopen`).
- [`before/semgrep.txt`](before/semgrep.txt): one finding, the same `urlopen`.
- [`before/zizmor-auditor.txt`](before/zizmor-auditor.txt): no concurrency limit in `ci.yml`, two unnamed jobs.
- pip-audit and npm audit: no known vulnerabilities.

## The real fault

[`tools/repro_ollama.py`](tools/repro_ollama.py) starts four local HTTP servers (the model endpoint, a proxy, a redirector and "another host") and calls the client at b47231b:

```
proxy -> answer from proxy ['proxy POST http://localhost:36681/api/chat body=122']
redirect -> answer from other-host ['redirector POST /api/chat body=122', 'other-host GET /elsewhere body=0']
```

- **Proxy:** with `HTTP_PROXY` set (or a system proxy), the 122-byte prompt went to the proxy, and the proxy's reply was returned as the model's answer.
- **Redirect:** a 302 sent the client to another host, and that host's reply was returned as the model's answer. The prompt itself wasn't resent, because urllib turns a redirected POST into a GET.

The same script against the fixed client:

```
proxy -> answer from ollama ['ollama POST /api/chat body=122']
redirect raised ConnectionError ['redirector POST /api/chat body=122']
```

In pytest, the first proxy test also broke every later request in the same process: `urlopen` caches its opener, proxy included, for the life of the process.

`tests/test_ollama_network_boundary.py` pins the fix in 25 tests. 17 exercise the Ollama client, and each was run alone (a fresh process each, so the cached opener can't carry over) against the b47231b client:
- **14 fail:** proxies from `HTTP_PROXY`, `http_proxy` and the system proxy (`getproxies`); 301, 302 and 303 redirects; and endpoints with a query, fragment, parameters, whitespace, a bad port or a colon in the host.
- **3 pass, as expected:** 307 and 308, which urllib already refuses for a POST, and a path, which the old check already refused. They guard against future changes.

The other 8 check the rebuilt URL and the trace endpoint. With the fix, all 25 pass on Windows and Ubuntu. The first version of these tests claimed 12 of 13 failed against the old client. Run alone, four of those passed: two `ALL_PROXY` cases, which urllib never applies to `http` URLs, and 307 and 308. They had failed in a whole-file run only because an earlier test left urllib's cached opener pointing at a dead proxy. The review caught this.

## After

- [`after/ruff.txt`](after/ruff.txt): `All checks passed!` with `S` selected. Each exception in `src` and `scripts` is marked inline with its reason.
- [`after/bandit.txt`](after/bandit.txt): 27 low, no medium. Bandit doesn't read ruff's `noqa` markers, so the same asserts, seeded generators and subprocess calls still appear, plus the scan script's own subprocess call. `B310` is gone because the client now calls its own opener instead of `urlopen`, not because Bandit checked the URL; ruff's `S310` on the `Request` is still marked inline, and the tests above are what show the URL is safe.
- [`after/zizmor-auditor.txt`](after/zizmor-auditor.txt): no findings.
- [`after/security_scan.txt`](after/security_scan.txt): Semgrep (626 files, no findings), zizmor (auditor persona), pip-audit (strict) and npm audit on both trees, all clean.

## The scan is live

[`tools/canary_bad.py.txt`](tools/canary_bad.py.txt) has seven planted faults. Copied into `src` for one run:
- **ruff:** flagged all seven (`S101`, `S105`, `S301`, `S307`, `S310`, `S506`, `S602`);
- **Semgrep:** flagged four (`subprocess-shell-true`, `eval-detected`, `avoid-pickle`, `dynamic-urllib-use-detected`); it missed `yaml.load`, the password and the assert.

## Checks

- **Ubuntu:** 2,083 passed; ruff, format and pyright clean; wheel smoke test passed.
- **Windows:** 1,997 passed and 4 skipped (symlinks; the three Hypothesis files are blocked by Smart App Control); wheel smoke test and lock check passed.

## Limits

- Pattern scanners find known patterns; a clean scan isn't proof of security.
- The OpenTelemetry gRPC exporter in the demo wasn't tested for proxy handling. Its endpoint is now checked like Ollama's; disabling its proxy is ticketed in the release audit.
- zizmor's online audits weren't run; they need a GitHub token.
- CodeQL wasn't run: its licence needs GitHub Advanced Security for a private repository.
