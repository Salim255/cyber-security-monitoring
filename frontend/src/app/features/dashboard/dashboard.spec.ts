import { provideZonelessChangeDetection } from "@angular/core";
import { TestBed } from "@angular/core/testing";
import { provideHttpClient } from "@angular/common/http";
import {
  provideHttpClientTesting,
  HttpTestingController,
} from "@angular/common/http/testing";
import { provideRouter } from "@angular/router";
import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { Dashboard } from "./dashboard";
import { organization } from "../../core/api";

describe("First dashboard workflow", () => {
  let http: HttpTestingController;
  beforeEach(() => {
    organization.set("1");
    TestBed.configureTestingModule({
      imports: [Dashboard],
      providers: [
        provideZonelessChangeDetection(),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
      ],
    });
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => {
    http.verify();
    TestBed.resetTestingModule();
    organization.set("");
  });
  async function snapshot(monitors: unknown[] = [], assets: unknown[] = []) {
    await new Promise((resolve) => setTimeout(resolve, 10));
    http.expectOne("/api/v1/dashboard/summary").flush({
      assets: assets.length,
      active_agents: 0,
      active_alerts: 0,
      notifications: 0,
      online_assets: 0,
      offline_assets: 0,
    });
    http.expectOne("/api/v1/dashboard/infrastructure").flush(assets);
    http.expectOne("/api/v1/alerts").flush([]);
    http.expectOne("/api/v1/monitors").flush(monitors);
    http.expectOne("/api/v1/health").flush({ status: "ok" });
  }
  it("shows empty metrics rather than invented measurements", async () => {
    const fixture = TestBed.createComponent(Dashboard);
    http
      .expectOne("/api/v1/organizations")
      .flush([{ id: 1, name: "Local", role: "Owner" }]);
    await snapshot();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain(
      "Let your machine tell its story",
    );
    expect(fixture.nativeElement.textContent).toContain("No observation");
    expect(fixture.componentInstance.latest()).toBeNull();
    expect(fixture.componentInstance.summary()?.assets).toBe(0);
    fixture.destroy();
  });
  it("authorizes the exact loopback health URL and displays the persisted check", async () => {
    const fixture = TestBed.createComponent(Dashboard);
    const dashboard = fixture.componentInstance;
    http
      .expectOne("/api/v1/organizations")
      .flush([{ id: 1, name: "Local", role: "Owner" }]);
    await snapshot();
    dashboard.runCheck();
    http.expectOne("/api/v1/assets").flush([]);
    const asset = http.expectOne("/api/v1/assets");
    expect(asset.request.method).toBe("POST");
    expect(asset.request.body.authorization).toContain(dashboard.serviceUrl);
    asset.flush({ id: 9 });
    const monitor = http.expectOne("/api/v1/monitors");
    expect(monitor.request.body.url).toBe(dashboard.serviceUrl);
    expect(monitor.request.body.enabled).toBe(false);
    monitor.flush({
      id: 3,
      asset_id: 9,
      name: "Sentinel API health",
      url: dashboard.serviceUrl,
    });
    const run = http.expectOne("/api/v1/monitors/3/run");
    expect(run.request.method).toBe("POST");
    run.flush({ ok: true, status_code: 200, response_ms: 4.2, error: null });
    expect(dashboard.notice()).toContain("saved");
    await snapshot([
      {
        id: 3,
        asset_id: 9,
        name: "Sentinel API health",
        url: dashboard.serviceUrl,
      },
    ]);
    http.expectOne("/api/v1/monitors/3/history").flush([
      {
        id: 4,
        created: 1700000000,
        ok: true,
        status_code: 200,
        response_ms: 4.2,
        error: null,
      },
    ]);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain("Healthy");
    expect(fixture.nativeElement.textContent).toContain("4.2 ms");
    dashboard.runCheck();
    http
      .expectOne("/api/v1/monitors/3/run")
      .flush(
        { detail: "Local check unavailable" },
        { status: 503, statusText: "Unavailable" },
      );
    expect(dashboard.actionError()).toBe("Local check unavailable");
    expect(dashboard.running()).toBe(false);
    fixture.destroy();
  });
  it("keeps Viewer access read-only", async () => {
    const fixture = TestBed.createComponent(Dashboard);
    http
      .expectOne("/api/v1/organizations")
      .flush([{ id: 1, name: "Local", role: "Viewer" }]);
    await snapshot();
    fixture.detectChanges();
    expect(fixture.componentInstance.canManage()).toBe(false);
    fixture.componentInstance.runCheck();
    http.expectNone("/api/v1/assets");
    expect(
      (
        fixture.nativeElement.querySelector(
          ".check-actions button",
        ) as HTMLButtonElement
      ).disabled,
    ).toBe(true);
    fixture.destroy();
  });
});
