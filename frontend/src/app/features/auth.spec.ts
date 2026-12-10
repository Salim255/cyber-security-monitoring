import { provideZonelessChangeDetection } from "@angular/core";
import { TestBed } from "@angular/core/testing";
import { provideHttpClient } from "@angular/common/http";
import {
  provideHttpClientTesting,
  HttpTestingController,
} from "@angular/common/http/testing";
import { provideRouter, Router } from "@angular/router";
import { describe, it, expect, vi } from "vitest";
import { Auth } from "./auth";
import { organization, session } from "../core/api";

describe("Returning account login", () => {
  it("selects an accessible organization and opens the dashboard", () => {
    session.set("");
    organization.set("");
    TestBed.configureTestingModule({
      imports: [Auth],
      providers: [
        provideZonelessChangeDetection(),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
      ],
    });
    const router = TestBed.inject(Router);
    Object.defineProperty(router, "url", { value: "/login" });
    const navigate = vi.spyOn(router, "navigateByUrl").mockResolvedValue(true);
    const fixture = TestBed.createComponent(Auth);
    const http = TestBed.inject(HttpTestingController);
    fixture.componentInstance.form.setValue({
      email: "operator@example.test",
      password: "fixture123",
      name: "",
    });
    expect(fixture.componentInstance.form.valid).toBe(true);
    fixture.componentInstance.submit();
    http.expectOne("/api/v1/auth/login").flush({ token: "test-token" });
    http
      .expectOne("/api/v1/organizations")
      .flush([{ id: 7, name: "Workspace" }]);
    expect(organization()).toBe("7");
    expect(navigate).toHaveBeenCalledWith("/dashboard");
    http.verify();
    fixture.destroy();
    TestBed.resetTestingModule();
    session.set("");
    organization.set("");
    sessionStorage.clear();
  });
});
