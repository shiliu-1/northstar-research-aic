# Publishing the Local Repository to GitHub

The assignment requires a complete local `.git/` in the submitted ZIP. A remote
GitHub URL is optional ("if applicable"), and the repository does not currently
have one.

To add one after submission preparation:

1. Create an empty **private** GitHub repository for this project, without a
   generated README, license, or `.gitignore`.
2. Run these commands from the project folder:

```bash
git remote add origin https://github.com/<your-account>/<repo>.git
git push -u origin main
```

3. Put the resulting URL in the `Repository` section of `README.md` and commit
   that documentation change before making the final ZIP.

Never paste a token into the URL, README, command history, or project files.
Use GitHub's normal credential manager or SSH authentication.

The submitted ZIP already contains the complete local history, so no remote
access is required for a reviewer to inspect the commits.
