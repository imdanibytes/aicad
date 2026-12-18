# Security

## Reporting a vulnerability

Please report security problems privately, through GitHub's private vulnerability reporting: open the repository's **Security** tab and choose **Report a vulnerability** ([direct link](https://github.com/imdanibytes/aicad/security/advisories/new)). Don't open a public issue for one.

Say what the problem is, the aicad version (`pip show aicad`, or `uv pip show aicad` in a uv project), how to reproduce it, and what an attacker could do with it. We will acknowledge the report, keep you told of progress, and credit you in the advisory unless you would rather not be named.

## Supported versions

aicad is pre-1.0. Fixes land on `master` and go out in the next release; older releases are not patched.

## A project is code

An aicad project is Python. `aicad build`, `render`, `export`, `check`, `run` and the MCP server's tools all import and run a project's part files, its `checks()` and any kit or catalog package it installs. **Building an untrusted project is running untrusted code**, with your user's permissions. The same holds for a catalog package from a remote index (`aicad catalog --install`).

aicad's build worker, caches and import checks are there for correctness, not as a sandbox. Open a project you didn't write, or a model an AI produced from someone else's prompt, only in a container or virtual machine you are willing to lose. Reports of ways round the worker or the loader are welcome, but the fact that a project can run code is by design and not a vulnerability.
