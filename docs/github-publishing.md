# GitHub Repository

The assignment requires a complete local `.git/` in the submitted ZIP. A remote
GitHub URL is optional ("if applicable"); this project publishes the complete
history to:

<https://github.com/shiliu-1/northstar-research-aic>

The public GitHub mirror is privacy-sanitized (`ws` and the `shiliu-1`
dedicated GitHub noreply address), while the local submission branch retains
the complete course identity and original development history. Do not run
`git pull` from the sanitized mirror into the local submission folder.

To verify the remote separately:

```bash
git remote -v
git fetch origin
git status
```

Never paste a token into the URL, README, command history, or project files.
Use GitHub's official browser/device authorization, Git Credential Manager, or
SSH authentication.

The submitted ZIP also contains the complete local history, so a reviewer can
inspect every commit without network access.

GitHub Actions runs `python -m unittest discover -s tests -v` from
`.github/workflows/tests.yml` for every push and pull request.
