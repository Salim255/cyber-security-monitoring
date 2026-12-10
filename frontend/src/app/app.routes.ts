import { Routes, Router } from "@angular/router";
import { inject } from "@angular/core";
import { session, organization } from "./core/api";
const guard = () =>
  session() ? true : inject(Router).createUrlTree(["/login"]);
const orgGuard = () =>
  organization() ? true : inject(Router).createUrlTree(["/organizations"]);
export const routes: Routes = [
  {
    path: "",
    pathMatch: "full",
    loadComponent: () =>
      import("./features/landing/landing").then((m) => m.Landing),
  },
  {
    path: "dashboard",
    canActivate: [guard, orgGuard],
    loadComponent: () =>
      import("./features/dashboard/dashboard").then((m) => m.Dashboard),
  },
  ...["login", "register"].map((path) => ({
    path,
    loadComponent: () => import("./features/auth").then((m) => m.Auth),
  })),
  ...[
    "organizations",
    "infrastructure",
    "assets",
    "assets/:id",
    "agents",
    "agents/:id",
    "metrics",
    "monitoring",
    "monitoring/:id",
    "alerts",
    "alerts/:id",
    "alert-policies",
    "notifications",
    "notifications/queue",
    "notifications/history",
    "notifications/inbox",
    "settings",
    "settings/profile",
    "settings/organization",
    "settings/email",
  ].map((path) => ({
    path,
    canActivate: path === "organizations" ? [guard] : [guard, orgGuard],
    loadComponent: () =>
      import("./features/workspace").then((m) => m.Workspace),
  })),
  { path: "**", redirectTo: "" },
];
