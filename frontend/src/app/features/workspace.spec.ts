import { provideZonelessChangeDetection } from "@angular/core";
import { TestBed } from "@angular/core/testing";
import { provideHttpClient } from "@angular/common/http";
import {
  provideHttpClientTesting,
  HttpTestingController,
} from "@angular/common/http/testing";
import { provideRouter, Router } from "@angular/router";
import { Workspace } from "./workspace";
import { organization } from "../core/api";
import { describe, it, expect, afterEach } from "vitest";
describe("Workspace observations", () => {
  afterEach(() => {
    organization.set("");
    TestBed.resetTestingModule();
  });
  it("renders genuine dashboard counts and an enrollment empty state", async () => {
    organization.set("1");
    TestBed.configureTestingModule({
      imports: [Workspace],
      providers: [
        provideZonelessChangeDetection(),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
      ],
    });
    const router = TestBed.inject(Router);
    Object.defineProperty(router, "url", { value: "/dashboard" });
    const fixture = TestBed.createComponent(Workspace);
    const http = TestBed.inject(HttpTestingController);
    http.expectOne("/api/v1/organizations").flush([{ id: 1, name: "Local" }]);
    await new Promise((r) => setTimeout(r, 10));
    http.expectOne("/api/v1/dashboard/infrastructure").flush([]);
    http.expectOne("/api/v1/dashboard/summary").flush({
      assets: 0,
      active_agents: 0,
      active_alerts: 0,
      notifications: 0,
    });
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain(
      "No infrastructure enrolled",
    );
    expect(fixture.componentInstance.stats()["assets"]).toBe(0);
    fixture.destroy();
    http.verify();
  });
  it("filters only persisted records and leaves missing measurements empty", () => {
    organization.set("1");
    TestBed.configureTestingModule({
      imports: [Workspace],
      providers: [
        provideZonelessChangeDetection(),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
      ],
    });
    Object.defineProperty(TestBed.inject(Router), "url", { value: "/alerts" });
    const fixture = TestBed.createComponent(Workspace);
    const http = TestBed.inject(HttpTestingController);
    http.expectOne("/api/v1/organizations").flush([]);
    http.expectOne("/api/v1/alerts").flush([
      { id: 1, name: "CPU", severity: "warning" },
      { id: 2, name: "Memory", severity: "critical" },
    ]);
    fixture.componentInstance.search = "critical";
    expect(fixture.componentInstance.filtered().length).toBe(1);
    expect(fixture.componentInstance.points("cpu_percent")).toBe("");
    fixture.destroy();
    http.verify();
  });
});
