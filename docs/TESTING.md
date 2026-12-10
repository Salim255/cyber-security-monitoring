# Validation record — 2026-12-10

Host: macOS arm64, Python 3.9.2, Node 20.19.5. Taiga was not used.

Executed results:

| Check | Actual result |
|---|---|
| Alembic upgrade and current | Successful; 0002 (head) |
| Python workflow/security/SMTP/collector suite | 12 passed |
| Angular TestBed | 5 passed in 2 files |
| Angular production build | Successful |
| Isolated offline demonstration | PASS: actual metrics, alert, acknowledgement, recovery, two MIME messages, restart persistence |
| Installed-Chrome browser workflow | PASS: register, login, organization, authorized asset, enrollment, standalone collector, persisted chart, dashboard; no browser runtime errors |
| pip check | No broken requirements |
| npm production audit | Zero findings |
| Git whitespace check | Passed |

Tests use an isolated temporary database. Synthetic resource/threshold fixtures occur
only in tests. Real system tests collect genuine measurements and report permission
limits. The local demonstration removes its temporary records. Browser fixtures and
agent credentials are created only in a private temporary directory and removed afterward.
The browser driver uses installed Chrome rather than downloading a browser. Its default
path is macOS-specific; set CHROME_PATH on Linux. No browser binary is committed.

```sh
.venv/bin/python -m pytest -q backend/tests agent/tests
npm test --prefix frontend
npm run build --prefix frontend
.venv/bin/python scripts/offline_demo.py
node frontend/browser-smoke.mjs
```

The development sandbox denied some psutil readings, loopback binding and Angular worker
execution. Those tests were rerun with approved ordinary-user access and passed. Protected
macOS process measurements still report AccessDenied; no permissions are bypassed.

A live loopback SMTP test verifies actual smtplib transmission and aiosmtpd acceptance.
A separate sink test verifies original-message persistence and Message-ID deduplication.
The full demo uses local outbox mode. No test claims external delivery.

Development npm advisories remain: 16 moderate and 1 high, zero critical in the final
installation audit. Angular 20's test runner declares Vitest 3 support;
Vitest 3 itself has a moderate advisory. Tinypool is overridden to patched 2.1.2 and is
validated by the test run. The patched tar 8 release requires Node >=22, so the Node 20
compatible tar dependency remains advisory-affected. Other moderate build-tool findings
are recorded by npm audit. These development tools do not ship in the production browser
bundle. Do not interpret production audit zero as proof of overall application security.
Upgrade the build environment and revalidate the complete graph before release.

Unverified: physically disconnected installation, Taiga, Linux collector permissions,
Windows process lifecycle, extended concurrency/load/crash tests, seven-day soak and
complete keyboard/screen-reader accessibility. These remain release acceptance work.

## Landing/dashboard update

The frontend suite now has 8 passing tests across four files. New cases cover automatic
organization selection after login, honest empty metric states, the asset → monitor →
check → persisted history workflow, failure feedback, and read-only Viewer access.
The production build succeeds without Angular template warnings. The browser workflow
also exercises the public landing page, actual loopback health check, returning-user
redirect, genuine agent metrics, and mobile overflow detection.
