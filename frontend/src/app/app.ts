import { toSignal } from "@angular/core/rxjs-interop";
import { filter, map, startWith } from "rxjs";
import { Component, inject, signal, effect, computed } from "@angular/core";
import {
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
  Router,
  NavigationEnd,
} from "@angular/router";
import { Api, session, organization } from "./core/api";
@Component({
  selector: "app-root",
  standalone: true,
  imports: [RouterLink, RouterLinkActive, RouterOutlet],
  template: ` @if (showShell()) {
      <div class="shell" [class.compact]="collapsed()">
        <aside>
          <a class="brand" routerLink="/dashboard"
            ><span class="brand-mark">S</span
            ><strong>SENTINEL<small>LOCAL OPERATIONS</small></strong></a
          >
          <div class="nav-label">WORKSPACE</div>
          <nav>
            @for (item of links; track item.path) {
              <a [routerLink]="item.path" routerLinkActive="active"
                ><span>{{ item.icon }}</span
                >{{ item.label }}</a
              >
            }
          </nav>
          <div class="sidebar-bottom">
            <span class="dot"></span> Offline-first · v0.1<br /><small
              >All records remain on this machine</small
            >
          </div>
        </aside>
        <section class="main">
          <header>
            <button
              class="icon"
              aria-label="Toggle sidebar"
              (click)="collapsed.set(!collapsed())"
            >
              ☰</button
            ><span class="muted">Infrastructure & security operations</span>
            <div class="header-right">
              <span class="badge">LOCAL MODE</span
              ><button (click)="theme()" aria-label="Switch theme">◐</button
              ><button (click)="api.logout()">Sign out</button>
            </div>
          </header>
          <main><router-outlet /></main>
        </section>
      </div>
    } @else {
      <router-outlet />
    }`,
  styleUrl: "./app.css",
})
export class App {
  api = inject(Api);
  router = inject(Router);
  url = toSignal(
    this.router.events.pipe(
      filter((event): event is NavigationEnd => event instanceof NavigationEnd),
      map((event) => event.urlAfterRedirects),
      startWith(this.router.url),
    ),
  );
  showShell = computed(
    () =>
      !!session() &&
      !["/", "/login", "/register"].includes(
        (this.url() ?? "/").split("?")[0].split("#")[0],
      ),
  );
  session = session;
  organization = organization;
  collapsed = signal(false);
  links = [
    { path: "/dashboard", icon: "◫", label: "Overview" },
    { path: "/organizations", icon: "▦", label: "Organizations" },
    { path: "/assets", icon: "▤", label: "Infrastructure" },
    { path: "/agents", icon: "⌁", label: "Monitoring agents" },
    { path: "/metrics", icon: "↗", label: "Metric explorer" },
    { path: "/monitoring", icon: "◎", label: "Service availability" },
    { path: "/alerts", icon: "△", label: "Alerts" },
    { path: "/alert-policies", icon: "⚑", label: "Detection rules" },
    { path: "/notifications", icon: "✉", label: "Notifications" },
    { path: "/notifications/inbox", icon: "▣", label: "Local outbox" },
    { path: "/settings", icon: "⚙", label: "Settings" },
  ];
  constructor() {
    effect(() => {
      if (session())
        this.api.get<{ theme?: string }>("users/me/preferences").subscribe({
          next: (p) =>
            document.documentElement.classList.toggle(
              "light",
              p.theme === "light",
            ),
          error: () => {},
        });
    });
  }
  theme() {
    document.documentElement.classList.toggle("light");
    this.api.http
      .patch("/api/v1/users/me/preferences", {
        theme: document.documentElement.classList.contains("light")
          ? "light"
          : "dark",
        refresh_seconds: 5,
      })
      .subscribe({ error: () => {} });
  }
}
