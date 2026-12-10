import { Component, DestroyRef, inject, signal, computed } from "@angular/core";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import { RouterLink } from "@angular/router";
import { takeUntilDestroyed } from "@angular/core/rxjs-interop";
import {
  EMPTY,
  Subscription,
  catchError,
  finalize,
  forkJoin,
  map,
  of,
  switchMap,
  timer,
} from "rxjs";
import { Api, organization } from "../../core/api";
interface Organization {
  id: number;
  name: string;
  role: string;
}
interface Summary {
  assets: number;
  active_agents: number;
  active_alerts: number;
  notifications: number;
  online_assets: number;
  offline_assets: number;
}
type MetricName = "cpu_percent" | "memory_percent" | "disk_percent";
interface Measurement {
  timestamp: number;
  stale?: boolean;
  cpu_percent?: number | null;
  memory_percent?: number | null;
  disk_percent?: number | null;
  network_received_bps?: number | null;
  network_sent_bps?: number | null;
}
interface Asset {
  id: number;
  name: string;
  type: string;
  archived?: boolean;
  environment: string;
  health: { status: string };
  latest: Measurement | null;
}
interface Monitor {
  id: number;
  asset_id: number;
  name: string;
  url: string;
}
interface Check {
  id: number;
  created: number;
  ok: boolean;
  status_code: number | null;
  response_ms: number;
  error: string | null;
}
interface Alert {
  id: number;
  name: string;
  severity: string;
  status: string;
  created: number;
}
interface Agent {
  id: number;
  online: boolean;
}
@Component({
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: "./dashboard.html",
  styleUrl: "./dashboard.css",
})
export class Dashboard {
  api = inject(Api);
  destroyRef = inject(DestroyRef);
  org = organization;
  organizations = signal<Organization[]>([]);
  summary = signal<Summary | null>(null);
  assets = signal<Asset[]>([]);
  alerts = signal<Alert[]>([]);
  checks = signal<Check[]>([]);
  history = signal<Measurement[]>([]);
  loading = signal(true);
  running = signal(false);
  error = signal("");
  actionError = signal("");
  notice = signal("");
  refreshed = signal<number | null>(null);
  selectedAsset = signal<number | null>(null);
  metric = signal<MetricName>("cpu_percent");
  apiAvailable = signal(false);
  monitor = signal<Monitor | null>(null);
  private poll?: Subscription;
  private action?: Subscription;
  today = new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
  }).format(new Date());
  currentAsset = computed(
    () => this.assets().find((a) => a.id === this.selectedAsset()) ?? null,
  );
  latest = computed(() => this.currentAsset()?.latest ?? null);
  stale = computed(
    () => !this.latest() || Date.now() / 1000 - this.latest()!.timestamp > 30,
  );
  activeAlerts = computed(() =>
    this.alerts()
      .filter((a) => a.status !== "resolved")
      .slice(0, 4),
  );
  canManage = computed(() =>
    ["Owner", "Administrator"].includes(
      this.organizations().find((o) => String(o.id) === this.org())?.role ?? "",
    ),
  );
  latestCheck = computed<Check | null>(() => this.checks()[0] ?? null);
  definitions: { key: MetricName; label: string; color: string }[] = [
    { key: "cpu_percent", label: "CPU", color: "#69d8ad" },
    { key: "memory_percent", label: "Memory", color: "#92a9ff" },
    { key: "disk_percent", label: "Disk", color: "#e4bc7b" },
  ];
  serviceUrl = (() => {
    const port = location.port === "4201" ? "8001" : location.port || "8001";
    return `http://127.0.0.1:${port}/api/v1/health`;
  })();
  constructor() {
    this.api
      .get<Organization[]>("organizations")
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: (rows) => {
          this.organizations.set(rows);
          if (!rows.some((o) => String(o.id) === this.org()) && rows.length)
            this.api.select(String(rows[0].id));
          this.refresh();
        },
        error: (e) => {
          this.error.set(this.message(e));
          this.loading.set(false);
        },
      });
    this.destroyRef.onDestroy(() => {
      this.poll?.unsubscribe();
      this.action?.unsubscribe();
    });
  }
  message(error: { error?: { detail?: unknown } }) {
    return typeof error.error?.detail === "string"
      ? error.error.detail
      : "Unable to reach the local backend. Check that Uvicorn is running, then try again.";
  }
  changeOrganization(value: string) {
    if (this.running()) return;
    this.api.select(value);
    this.summary.set(null);
    this.assets.set([]);
    this.history.set([]);
    this.checks.set([]);
    this.monitor.set(null);
    this.selectedAsset.set(null);
    this.notice.set("");
    this.refresh();
  }
  refresh() {
    this.poll?.unsubscribe();
    if (!this.org()) {
      this.loading.set(false);
      return;
    }
    this.loading.set(true);
    this.poll = timer(0, 5000)
      .pipe(
        switchMap(() =>
          forkJoin({
            summary: this.api.get<Summary>("dashboard/summary"),
            assets: this.api.get<Asset[]>("dashboard/infrastructure"),
            alerts: this.api.get<Alert[]>("alerts"),
            monitors: this.api.get<Monitor[]>("monitors"),
            health: this.api.get<{ status: string }>("health"),
          }).pipe(
            switchMap((snapshot) => {
              const assets = snapshot.assets.filter((a) => !a.archived);
              const selected =
                assets.find((a) => a.id === this.selectedAsset()) ??
                assets.find((a) => a.latest) ??
                assets[0];
              const monitor = snapshot.monitors.find(
                (m) => m.url === this.serviceUrl,
              );
              return forkJoin({
                history: selected
                  ? this.api.get<Measurement[]>(
                      `metrics/series?asset_id=${selected.id}&hours=0.25`,
                    )
                  : of([] as Measurement[]),
                checks: monitor
                  ? this.api.get<Check[]>(`monitors/${monitor.id}/history`)
                  : of([] as Check[]),
              }).pipe(
                map((details) => ({
                  ...snapshot,
                  ...details,
                  selected,
                  monitor,
                })),
              );
            }),
            catchError((e) => {
              this.error.set(this.message(e));
              this.apiAvailable.set(false);
              this.loading.set(false);
              return EMPTY;
            }),
          ),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((snapshot) => {
        this.error.set("");
        this.summary.set(snapshot.summary);
        this.assets.set(snapshot.assets.filter((a) => !a.archived));
        this.alerts.set(snapshot.alerts);
        this.history.set(snapshot.history);
        this.checks.set(snapshot.checks);
        this.monitor.set(snapshot.monitor ?? null);
        this.selectedAsset.set(snapshot.selected?.id ?? null);
        this.apiAvailable.set(snapshot.health.status === "ok");
        this.refreshed.set(Date.now());
        this.loading.set(false);
      });
  }
  chooseAsset(value: string) {
    this.selectedAsset.set(Number(value));
    this.history.set([]);
    this.refresh();
  }
  runCheck() {
    if (this.running() || !this.canManage()) return;
    this.running.set(true);
    this.actionError.set("");
    this.notice.set("");
    const existing = this.monitor();
    const setup = existing
      ? of(existing)
      : this.api
          .get<{ id: number; name: string; archived?: boolean }[]>("assets")
          .pipe(
            switchMap((assets) => {
              const asset = assets.find(
                (a) => a.name === "Sentinel local API" && !a.archived,
              );
              return asset
                ? of(asset)
                : this.api.post<{ id: number }>("assets", {
                    name: "Sentinel local API",
                    type: "Local HTTP service",
                    environment: "development",
                    criticality: "medium",
                    authorization: `User authorized an HTTP GET availability check of ${this.serviceUrl} from the dashboard.`,
                  });
            }),
            switchMap((asset) =>
              this.api.post<Monitor>("monitors", {
                asset_id: asset.id,
                name: "Sentinel API health",
                url: this.serviceUrl,
                authorization: `Explicit dashboard authorization for HTTP GET ${this.serviceUrl}`,
                method: "GET",
                expected_status: 200,
                interval: 30,
                timeout: 3,
                enabled: false,
              }),
            ),
          );
    this.action = setup
      .pipe(
        switchMap((monitor) => {
          this.monitor.set(monitor);
          return this.api.post<Omit<Check, "id" | "created">>(
            `monitors/${monitor.id}/run`,
            {},
          );
        }),
        finalize(() => this.running.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (result) => {
          this.notice.set(
            result.ok
              ? "Health check passed. Your observation has been saved."
              : "The service did not return its expected status. The failed observation has been saved.",
          );
          this.refresh();
        },
        error: (e) => this.actionError.set(this.message(e)),
      });
  }
  percent(value: number | null | undefined) {
    return value == null ? "—" : value.toFixed(1) + "%";
  }
  rate(value: number | null | undefined) {
    if (value == null) return "—";
    return value >= 1048576
      ? (value / 1048576).toFixed(1) + " MB/s"
      : value >= 1024
        ? (value / 1024).toFixed(1) + " KB/s"
        : value.toFixed(0) + " B/s";
  }
  path() {
    const rows = this.history();
    if (!rows.length) return "";
    const start = rows[0].timestamp;
    const span = Math.max(1, rows[rows.length - 1].timestamp - start);
    let previous: number | null = null;
    return rows
      .map((row) => {
        const value = row[this.metric()];
        if (value == null) {
          previous = null;
          return "";
        }
        const command =
          previous == null || row.timestamp - previous > 30 ? "M" : "L";
        previous = row.timestamp;
        return `${command}${(((row.timestamp - start) / span) * 700).toFixed(2)},${(140 - value * 1.2).toFixed(2)}`;
      })
      .join(" ");
  }
  aggregate() {
    const values = this.history()
      .map((p) => p[this.metric()])
      .filter((v): v is number => v != null);
    return values.length
      ? {
          min: Math.min(...values),
          max: Math.max(...values),
          average: values.reduce((a, b) => a + b, 0) / values.length,
          count: values.length,
        }
      : null;
  }
}
