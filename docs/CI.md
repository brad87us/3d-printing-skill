# Repository quality checks

These checks are separate from the installable skill and its versioned release.
The GitHub workflow runs on pull requests to main and pushes to main, using a
standard Ubuntu runner and Python 3.12. It has a read-only repository token,
does not persist checkout credentials, and does not publish, install the
ChatGPT skill, invoke external printer services, or deploy anything.

See [Actions runs](https://github.com/brad87us/3d-printing-skill/actions) for
actual run results. A passing result is evidence only for the tested commit,
environment and synthetic tests. A missing or failing run is not a pass.

## Local reproduction

In an isolated Python 3.12 environment, after inspecting the source:

```sh
python -m pip install --only-binary=:all: -r requirements-dev.txt -r requirements-ci.txt
python -m pip check
python -m coverage run --source=scripts -m unittest discover -s tests -v
python -m coverage report -m
python -m ruff check --select E,F --output-format github scripts tests
python -m ruff format --check scripts tests
python -m ruff check --select E9,F63,F7,F82 --output-format github scripts tests
```

The checked-in Ruff configuration sets an 88-character target, Python 3.12,
and E/F lint rules for scripts and tests. The Python lint job fails on E/F
lint violations, formatting differences, or focused syntax/undefined-name
violations. Fix findings locally before merging. Narrow, documented exceptions
remain permitted by the checked-in configuration or source directives.
Changing these rules or required status checks is a separate review and
approval decision.

Keep exceptions narrow and justified. Three test imports intentionally follow
local path setup (E402). Six docstrings retain exact text in adjacent string
literals under tightly scoped formatter directives; some supply CLI help.
Do not silence unrelated findings with broad exclusions.
No automatic source fixes or merges are performed. Existing direct development
pins are reused, not replaced. Transitive dependencies are not locked; the first
hosted install is a real compatibility check, and a missing binary wheel may
cause it to fail. Tool versions are explicit in requirements-ci.txt.

Coverage reports in-process executed Python lines; subprocess coverage is not
configured. No minimum threshold has been established. Neither coverage,
linting, nor regression success establishes design correctness, slicer behavior,
physical fit, material strength, code provenance or security certification.

## Security and dependency monitoring

GitHub CodeQL code scanning and Dependabot alerts are repository configuration
separate from this workflow. Consult the repository Security tab for enabled
features, actual results and findings. Review alerts in context before making
changes; never treat a lack of alerts as a security audit. See
[security reporting](../SECURITY.md) and [validation history](VALIDATION.md).

Official references: [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax),
[secure use](https://docs.github.com/en/actions/reference/security/secure-use),
[CodeQL](https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-code-scanning),
[Dependabot alerts](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependabot-alerts).
