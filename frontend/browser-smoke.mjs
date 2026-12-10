// Isolated browser smoke workflow. Uses installed Chrome; no browser downloads.
import { chromium } from "playwright-core";
import { spawn, spawnSync } from "node:child_process";
import { mkdtempSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";
const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const folder = mkdtempSync(resolve(tmpdir(), "sentinel-browser-"));
const python = resolve(root, ".venv/bin/python");
const env = {
  ...process.env,
  APP_DATA_DIR: folder,
  EMAIL_TRANSPORT: "local_outbox",
};
const migrate = spawnSync(
  python,
  ["-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
  { cwd: root, env, encoding: "utf8" },
);
assert.equal(migrate.status, 0, migrate.stderr);
const port = process.env.BROWSER_TEST_PORT || "18001";
const backend = spawn(
  python,
  [
    "-m",
    "uvicorn",
    "backend.app.main:app",
    "--host",
    "127.0.0.1",
    "--port",
    port,
    "--log-level",
    "error",
  ],
  { cwd: root, env, stdio: "ignore" },
);
let browser, agent;
try {
  for (let i = 0; i < 100; i++) {
    try {
      if ((await fetch(`http://127.0.0.1:${port}/api/v1/health`)).ok) break;
    } catch {}
    await new Promise((r) => setTimeout(r, 100));
  }
  browser = await chromium.launch({
    executablePath:
      process.env.CHROME_PATH ||
      "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    headless: true,
  });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1000 },
  });
  page.setDefaultTimeout(15000);
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.route("**/*", (route) =>
    new URL(route.request().url()).hostname === "127.0.0.1"
      ? route.continue()
      : route.abort(),
  );
  await page.goto(`http://127.0.0.1:${port}/`);
  await page.getByRole("heading", { name: /Know what’s running/ }).waitFor();
  await page.screenshot({
    path: resolve(tmpdir(), "sentinel-landing.png"),
    fullPage: true,
  });
  await page.goto(`http://127.0.0.1:${port}/register`);
  await page.getByLabel("Name", { exact: true }).fill("Browser test operator");
  await page.getByLabel("Email", { exact: true }).fill("browser@example.test");
  await page
    .getByLabel("Password", { exact: false })
    .fill("browser-test-password");
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await page.waitForURL("**/login");
  await page.getByLabel("Email", { exact: true }).fill("browser@example.test");
  await page
    .getByLabel("Password", { exact: false })
    .fill("browser-test-password");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.waitForURL("**/organizations");
  await page.getByRole("button", { name: "+ Create", exact: true }).click();
  await page
    .getByRole("dialog")
    .getByLabel("name", { exact: true })
    .fill("Isolated browser workspace");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await page.getByRole("button", { name: "Open", exact: true }).click();
  await page.waitForURL("**/dashboard");
  await page.getByRole("button", { name: /Set up & run health check/ }).click();
  await page
    .getByRole("status")
    .filter({ hasText: "Health check passed" })
    .waitFor();
  await page
    .getByRole("button", { name: "Run health check", exact: false })
    .waitFor();
  await page
    .getByRole("link", { name: "▤ Infrastructure", exact: true })
    .click();
  await page.getByRole("button", { name: "+ Create", exact: true }).click();
  const dialog = page.getByRole("dialog");
  await dialog
    .getByLabel("name", { exact: true })
    .fill("Authorized browser test machine");
  await dialog
    .getByLabel("authorization", { exact: true })
    .fill("Explicit authorization for isolated browser test");
  await dialog
    .getByLabel("owner", { exact: true })
    .fill("Browser test operator");
  await dialog.getByRole("button", { name: "Save", exact: true }).click();
  await page
    .getByText("Authorized browser test machine", { exact: true })
    .waitFor();
  await page
    .getByRole("link", { name: "⌁ Monitoring agents", exact: true })
    .click();
  await page
    .getByRole("button", { name: "+ Enroll agent", exact: true })
    .click();
  await page
    .getByRole("dialog")
    .getByLabel("asset id", { exact: true })
    .selectOption({
      value: await page
        .getByRole("dialog")
        .getByRole("option", { name: /Authorized browser test machine/ })
        .getAttribute("value"),
    });
  await page.getByRole("button", { name: "Save", exact: true }).click();
  const credential = JSON.parse(await page.locator("pre").textContent());
  assert.ok(credential.token);
  const credentialFile = resolve(folder, "agent.json");
  writeFileSync(credentialFile, JSON.stringify(credential), { mode: 0o600 });
  agent = spawn(
    python,
    [
      "-m",
      "agent.main",
      "--credential-file",
      credentialFile,
      "--url",
      `http://127.0.0.1:${port}`,
      "--interval",
      "1",
      "--buffer",
      resolve(folder, "buffer.db"),
    ],
    { cwd: root, env, stdio: "ignore" },
  );
  await new Promise((r) => setTimeout(r, 2500));
  await page
    .getByRole("link", { name: "↗ Metric explorer", exact: true })
    .click();
  await page.getByLabel("Asset", { exact: true }).selectOption({ index: 1 });
  await page
    .getByRole("button", { name: "Query observations", exact: true })
    .click();
  await page
    .getByRole("img", { name: "cpu_percent history", exact: true })
    .waitFor();
  await page.getByRole("link", { name: "◫ Overview", exact: true }).click();
  await page
    .getByRole("combobox", { name: "Dashboard asset" })
    .selectOption({ label: "Authorized browser test machine" });
  await page.getByRole("img", { name: "Dashboard metric history" }).waitFor();
  await page.screenshot({
    path: resolve(tmpdir(), "sentinel-dashboard.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({
    path: resolve(tmpdir(), "sentinel-dashboard-mobile.png"),
    fullPage: true,
  });
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
    "Dashboard should fit mobile viewport",
  );
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.waitForURL("**/login");
  await page.getByLabel("Email", { exact: true }).fill("browser@example.test");
  await page
    .getByLabel("Password", { exact: false })
    .fill("browser-test-password");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.waitForURL("**/dashboard");
  assert.deepEqual(errors, []);
  console.log(
    JSON.stringify(
      {
        result: "PASS",
        browser: "installed Chrome",
        steps: [
          "public landing",
          "persistent local health check",
          "mobile dashboard",
          "returning login opens dashboard",
          "registration",
          "login",
          "organization creation",
          "authorized asset creation",
          "agent enrollment",
          "standalone real agent",
          "persisted metric chart",
          "dashboard",
        ],
        runtime_errors: errors,
        screenshot: resolve(tmpdir(), "sentinel-dashboard.png"),
      },
      null,
      2,
    ),
  );
} finally {
  const stop = async (child) => {
    if (!child || child.exitCode !== null || child.signalCode !== null) return;
    await new Promise((resolve) => {
      child.once("exit", resolve);
      child.kill("SIGTERM");
      const deadline = setTimeout(() => {
        if (child.exitCode === null && child.signalCode === null)
          child.kill("SIGKILL");
        resolve();
      }, 5000);
      deadline.unref();
    });
  };
  await stop(agent);
  if (browser) await browser.close();
  await stop(backend);
  rmSync(folder, { recursive: true, force: true });
}
