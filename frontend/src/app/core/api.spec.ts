import { provideZonelessChangeDetection } from "@angular/core";
import { TestBed } from "@angular/core/testing";
import { provideHttpClient, withInterceptors } from "@angular/common/http";
import {
  provideHttpClientTesting,
  HttpTestingController,
} from "@angular/common/http/testing";
import { provideRouter, Router } from "@angular/router";
import { Api, session, organization, authInterceptor } from "./api";
import { routes } from "../app.routes";
import { describe, it, expect, beforeEach, afterEach } from "vitest";
describe("Local API security context", () => {
  let api: Api;
  let http: HttpTestingController;
  beforeEach(() => {
    session.set("");
    organization.set("");
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideZonelessChangeDetection(),
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
        provideRouter(routes),
      ],
    });
    api = TestBed.inject(Api);
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());
  it("attaches selected organization and ephemeral session token", () => {
    session.set("test-token");
    api.select("17");
    api.get("assets").subscribe();
    const req = http.expectOne("/api/v1/assets");
    expect(req.request.headers.get("Authorization")).toBe("Bearer test-token");
    expect(req.request.headers.get("X-Organization-Id")).toBe("17");
    req.flush([]);
  });
  it("does not attach empty credentials", () => {
    api.get("health").subscribe();
    const req = http.expectOne("/api/v1/health");
    expect(req.request.headers.has("Authorization")).toBe(false);
    req.flush({ status: "ok" });
  });
  it("guards protected navigation before loading a workspace", async () => {
    const router = TestBed.inject(Router);
    await router.navigateByUrl("/dashboard");
    expect(router.url).toBe("/login");
  });
});
