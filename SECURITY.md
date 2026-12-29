# Security policy

## Report a vulnerability

**[Report it privately on GitHub](https://github.com/cholakhyanerik/wholagged/security/advisories/new).** Only you and
the maintainer can see the report. You need a GitHub account.

- Please don't open a public issue or pull request about it, and don't publish the details before a fix is out.
- Write in English, Russian or Armenian.

What helps:

- the part that is affected and its version (the first line of a copied report shows the app's), your operating
  system, and where you got the app: the Microsoft Store, PyPI or the source code;
- the steps to reproduce it, or a proof of concept;
- what an attacker gains, and what they need for it (for example, being on the same Wi-Fi).

Leave out passwords, tokens and other people's data.

What happens next:

- One person maintains wholagged, so there is no guaranteed response time. The answer comes in the private report.
- A fix ships as a new version. Then the report is published as a security advisory, with credit to you if you
  want it.
- There is no paid bounty program.

## Supported versions

Only the newest version gets security fixes: the newest one in the Microsoft Store, and the newest one on PyPI.

- The Microsoft Store updates the app by itself.
- From PyPI: `uvx wholagged@latest`, or `uv tool upgrade wholagged` if you installed it.

## In scope

- **The app:** the source code, the Microsoft Store app, and the PyPI packages `wholagged` and `dota-netcheck`. For
  example:
  - an answer from the network (Valve's servers, DNS, the router) that runs code, opens a program or a file, or
    misleads the app into connecting where it shouldn't;
  - an HTTPS connection whose certificate isn't checked;
  - a file planted where the app loads it (such as a DLL in the Downloads folder), or an attack by another user of the
    same computer;
  - private data, such as your public IP address, that gets into the copied report, or that the app sends beyond what the
    [privacy policy](https://wholagged.cholakhyanerik.workers.dev/privacy/) describes.
- **The releases:** the workflows in [`.github/workflows/`](.github/workflows/) and the build scripts in
  [`packaging/`](packaging/). For example, a way for someone else to get code into a release, or to reach the
  release secrets or the right to publish.
- **The website,** `https://wholagged.cholakhyanerik.workers.dev`. For example, a way to change what its visitors see.
- **Leaks:** a secret or someone's private details in the repository, its history, the workflow logs or a release. Say
  where it is; don't repeat it.

## Out of scope

- Services this project doesn't run: Valve and Steam, GitHub, PyPI, the Microsoft Store, Cloudflare. Report those to
  their owners.
- A flaw in Python, Qt or another dependency: report it to that project. Do tell us if wholagged ships the affected
  version and the flaw can be used through it.
- An attack that needs control of the player's computer or account in the first place.
- Getting a command past the checks in `.claude/hooks/`. They catch mistakes and aren't a security boundary: a public
  issue is fine, unless it exposes a secret or private data, or lets someone else run code.
- A wrong verdict, or a check that fails when it shouldn't: that is an ordinary
  [issue](https://github.com/cholakhyanerik/wholagged/issues).

Some hardening is already planned: see the epics marked `security` in [TASKS.md](TASKS.md). Report it anyway if the problem
is worse than described there.

## While testing

- Use your own computer, network and accounts. Test the workflows in your own fork, and the website from a local copy of
  [`web/public/`](web/public/).
- Stop as soon as you can show that something is possible, and report it. Don't publish a release or a package, change
  the live website, or use a secret you found.
- Don't run load or denial-of-service tests against the website, Valve's servers or anyone else.
- Don't open, change or keep other people's data.
