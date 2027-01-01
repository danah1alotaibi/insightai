# Security review

Reviewed January 2027 by reading the code, running the tests and scanning dependencies.
This was not an independent penetration test.

| Risk | Protection | Checked by |
|---|---|---|
| Reading another user's data | Every dataset route goes through one owner check and returns 404 | Tests call every route as another user and without signing in |
| Stolen passwords | Argon2id, same answer for unknown email and wrong password | Tests |
| Stolen session | 15-minute access token in memory, `httpOnly` `SameSite=Strict` refresh cookie that rotates. Late reuse ends all sessions | Tests |
| Guessing passwords | 10 attempts a minute per address | Test |
| SQL injection | SQLAlchemy with bound parameters, no SQL built from text | Code search |
| Script injection | React escaping, no raw HTML, Content-Security-Policy in production | Code search, browser test |
| Harmful uploads | Size checked before reading, content checked, zip bombs refused, row and column limits | Tests |
| Formula injection in exports | Cells that start with `=`, `+`, `-` or `@` are neutralised | Test |
| PDF loading outside content | The renderer may not fetch any address | Code |
| Leaked automation key | Keys reach datasets only, never the account. Only a hash is stored | Test |
| Known vulnerabilities | `pip-audit` and `npm audit` on every push | CI |

## The assistant

- **Prompt injection.** Product or region names can contain instructions. They are cut to one
  short line, stripped of markup and sent as tool data. More important, the tools are read-only,
  the server picks the dataset, and arguments are validated. A successful injection could make an
  answer misleading, but it cannot reach other data.
- **Invented numbers.** Every number is compared with the tool results. If one is missing, the
  answer is replaced.
- **Privacy.** Nothing is sent to a language model until the user agrees. Uploaded rows are never
  sent, but questions, totals and names such as products and regions are.

## Accepted risks

- CVE-2026-137940 in Pillow has no fix yet. Pillow is installed for WeasyPrint, and the affected
  ImageMath function is never called.
- A refresh token works again for 15 seconds after it was replaced. Without this, reloading a page
  twice quickly signed people out.
- After signing out, an access token stays valid for up to 15 minutes.
- Registration reveals whether an email is registered.
- Datasets are not encrypted separately inside the database.

## Report a problem

Please open a private security advisory on GitHub instead of a public issue.
