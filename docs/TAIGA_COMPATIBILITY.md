# Taiga compatibility

Status: NOT TESTED in Taiga. No compatibility claim is made.

Development validation used macOS arm64, Python 3.9.2, Node 20.19.5, npm 11.6.1 and
SQLite 3.54.0. Python 3.9 is an older development baseline; prepare a supported Python
version in the target environment and re-resolve/test compatible wheels before release.
Node is needed for frontend development/building, not for serving an already compiled SPA.

Required target checks: ordinary-user loopback binding on 8001/4201/1025 as applicable,
writable data directory, SQLite WAL/foreign-key support, working psutil collectors,
matching Argon2/CFFI/Pydantic-core wheels, installed frontend build-tool binaries if
rebuilding, and permission to observe the VM's own OS. Guest readings describe the VM,
not its physical host or neighboring VMs. Protected readings must remain unavailable.

Run scripts/verify_environment.py, migrations, Python tests, frontend build/tests, and
the isolated offline demo in the VM. Record their real results. Never transfer a macOS
virtual environment or assume esbuild/native wheel portability. No root privileges
are required for ordinary operation; missing host dependencies require an approved
administrator-prepared environment rather than runtime privilege escalation.
