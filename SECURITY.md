# Security policy

Please report a vulnerability privately, not in a public issue: open the repository's **Security** tab and choose **Report a vulnerability**. Include the version (`evalid --version`), the command you ran and a small synthetic input that shows the problem. Don't attach real prompts, outputs or customer data.

Only the latest release gets fixes while Evalid is pre-1.0.

In scope, for example: a report or JSON result that shows prompt or output text, a file written outside the allowed folder through `evalid mcp`, a crafted input file that runs code, or data sent off the machine. The [threat model](docs/security/stride.md) lists the boundaries Evalid is meant to keep, and [DR-0045](docs/decisions/DR-0045-local-mcp-server.md) gives the full rules for `evalid mcp`.

Out of scope: `evalid run` in a checkout you don't trust. It runs that checkout's own packages and Promptfoo config by design.
