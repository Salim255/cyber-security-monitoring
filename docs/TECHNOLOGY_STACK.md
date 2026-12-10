# Technology stack and reproducibility

Python 3.9+ baseline; FastAPI 0.128.8, Uvicorn 0.39.0, Pydantic 2.13.1,
SQLAlchemy 2.0.49, Alembic 1.16.5, argon2-cffi 25.1.0, psutil 7.2.2,
HTTPX 0.28.1, pytest 8.4.2 and aiosmtpd 1.4.6.

Angular 20.3.36 framework, Angular CLI/build 20.3.43, TypeScript 5.9.3,
RxJS 7.8.2, native CSS, locally rendered SVG, standalone lazy components,
Signals, Router, HttpClient and Reactive Forms for authentication.
Most workspace forms currently use template-driven ngModel; typed reactive feature
forms are an outstanding consistency improvement. Angular runs zoneless.

requirements.txt pins direct Python requirements; requirements.lock freezes the
installed transitive environment. package-lock.json captures npm resolution. Use
pip --no-index with prepared wheels and npm ci --offline with a complete matching cache.
Python wheels may require native psutil, Argon2/CFFI, Pydantic-core, MarkupSafe and
SQLAlchemy binaries. Frontend esbuild/rollup use platform-specific packages.

Vitest/jsdom with Angular TestBed and Playwright's driver are development-only tools.
Angular 20's unit-test builder is marked experimental. Test/dev dependencies still
have npm audit findings; see TESTING.md. Do not use forceful major dependency fixes
without compatibility validation. No React/Vue/Tailwind, Docker, Redis, AI or cloud
services are part of the platform.
