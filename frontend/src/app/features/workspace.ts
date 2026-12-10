import { Component, inject, signal, OnDestroy } from "@angular/core";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import { Router, RouterLink } from "@angular/router";
import { Api, organization } from "../core/api";
import { Subscription, timer, switchMap, forkJoin } from "rxjs";
type Row = Record<string, any>;
@Component({
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: "./workspace.html",
  styleUrl: "./workspace.css",
})
export class Workspace implements OnDestroy {
  api = inject(Api);
  router = inject(Router);
  org = organization;
  rows = signal<Row[]>([]);
  error = signal("");
  loading = signal(false);
  notice = signal("");
  stats = signal<Row>({});
  history = signal<Row[]>([]);
  latest = signal<Row | null>(null);
  organizations = signal<Row[]>([]);
  selectedAsset = "";
  hours = "1";
  search = "";
  formOpen = false;
  draft: Row = {};
  options = signal<Row[]>([]);
  monitorOptions = signal<Row[]>([]);
  editId: number | null = null;
  severity = "";
  status = "";
  assetFilter = "";
  settingsName = "";
  memberEmail = "";
  memberRole = "Viewer";
  templateName = "";
  templateText = "";
  templatePreview = signal("");
  settingsMessage = signal("");
  credential = signal("");
  detail = signal<Row | null>(null);
  sub?: Subscription;
  path = this.router.url.split("?")[0];
  section = this.path.split("/")[1];
  id = this.path.split("/")[2];
  title: Record<string, string> = {
    dashboard: "Operations overview",
    infrastructure: "Infrastructure",
    assets: "Infrastructure assets",
    agents: "Monitoring agents",
    metrics: "Metric explorer",
    monitoring: "Service availability",
    alerts: "Alert center",
    "alert-policies": "Detection rules",
    notifications: "Notification center",
    organizations: "Organizations",
    settings: "Workspace settings",
  };
  get heading() {
    return this.title[this.section] || "Workspace";
  }
  get endpoint() {
    return (
      (
        {
          infrastructure: "assets",
          monitoring: "monitors",
          notifications: this.path.endsWith("/inbox")
            ? "notifications/local-inbox"
            : this.path.endsWith("/history")
              ? "notifications/deliveries"
              : this.path.endsWith("/queue")
                ? "notifications/queue"
                : "notifications/policies",
        } as Record<string, string>
      )[this.section] || this.section
    );
  }
  constructor() {
    this.api.get<Row[]>("organizations").subscribe({
      next: (r) => {
        this.organizations.set(r);
        if (!this.org() && r.length) this.selectOrg(String(r[0]["id"]));
      },
      error: (e) => this.fail(e),
    });
    if (this.section === "organizations" || this.org()) this.load();
  }
  fail(e: any) {
    this.loading.set(false);
    this.error.set(
      typeof e.error?.detail === "string"
        ? e.error.detail
        : "Request failed. Verify the backend and your organization access.",
    );
  }
  selectOrg(id: string) {
    this.api.select(id);
    this.load();
  }
  load() {
    this.error.set("");
    this.loading.set(true);
    this.sub?.unsubscribe();
    if (this.section === "dashboard") {
      this.sub = timer(0, 5000)
        .pipe(
          switchMap(() =>
            forkJoin({
              summary: this.api.get<Row>("dashboard/summary"),
              assets: this.api.get<Row[]>("dashboard/infrastructure"),
            }),
          ),
        )
        .subscribe({
          next: (r) => {
            this.stats.set(r.summary);
            this.rows.set(r.assets);
            if (!this.selectedAsset && r.assets.length) {
              this.selectedAsset = String(r.assets[0]["id"]);
              this.query();
            }
            this.loading.set(false);
          },
          error: (e) => this.fail(e),
        });
      return;
    }
    if (this.section === "metrics") {
      this.api.get<Row[]>("assets").subscribe({
        next: (r) => {
          this.rows.set(r);
          this.loading.set(false);
        },
        error: (e) => this.fail(e),
      });
      return;
    }
    if (this.section === "settings") {
      this.api.get<Row>("auth/me").subscribe({
        next: (r) => {
          this.detail.set(r);
          this.loading.set(false);
        },
        error: (e) => this.fail(e),
      });
      return;
    }
    const endpoint =
      this.id && !["inbox", "queue", "history"].includes(this.id)
        ? this.endpoint + "/" + this.id
        : this.endpoint;
    this.api.get<Row[] | Row>(endpoint).subscribe({
      next: (r) => {
        if (Array.isArray(r)) this.rows.set(r);
        else this.detail.set(r);
        this.loading.set(false);
      },
      error: (e) => this.fail(e),
    });
  }
  filtered() {
    return this.rows().filter(
      (r) =>
        JSON.stringify(r).toLowerCase().includes(this.search.toLowerCase()) &&
        (!this.severity || r["severity"] === this.severity) &&
        (!this.status || r["status"] === this.status) &&
        (!this.assetFilter || String(r["asset_id"]) === this.assetFilter),
    );
  }
  keys(row: Row) {
    return Object.keys(row)
      .filter(
        (k) =>
          !["timeline", "attempts", "authorization", "created", "id"].includes(
            k,
          ),
      )
      .slice(0, 7);
  }
  display(value: any) {
    if (value === null) return "Unavailable";
    if (typeof value === "object") return JSON.stringify(value);
    return String(value);
  }
  create() {
    this.editId = null;
    this.formOpen = true;
    if (["agents", "monitoring", "alert-policies"].includes(this.section)) {
      this.api.get<Row[]>("assets").subscribe((r) => this.options.set(r));
      this.api
        .get<Row[]>("monitors")
        .subscribe((r) => this.monitorOptions.set(r));
    }
    if (this.section === "notifications")
      this.api
        .get<Row[]>("notifications/recipients")
        .subscribe((r) => this.options.set(r));
    this.draft = {
      name: "",
      type: "Local computer",
      environment: "development",
      criticality: "medium",
      authorization: "",
      owner: "",
      asset_id: 0,
      metric: "cpu_percent",
      threshold: 80,
      operator: ">",
      duration: 0,
      severity: "warning",
      enabled: true,
      url: "http://127.0.0.1:8001/api/v1/health",
      method: "GET",
      expected_status: 200,
      interval: 30,
      timeout: 3,
      recipient_id: 0,
      severities: ["warning", "high", "critical"],
    };
  }
  fields() {
    return (
      (
        {
          organizations: ["name"],
          assets: [
            "name",
            "type",
            "environment",
            "criticality",
            "authorization",
            "owner",
          ],
          infrastructure: [
            "name",
            "type",
            "environment",
            "criticality",
            "authorization",
            "owner",
          ],
          agents: ["asset_id"],
          "alert-policies": [
            "name",
            "asset_id",
            "metric",
            "threshold",
            "operator",
            "duration",
            "severity",
            "enabled",
            ...(this.draft["metric"] === "service_unavailable"
              ? ["monitor_id"]
              : []),
          ],
          monitoring: [
            "name",
            "asset_id",
            "url",
            "authorization",
            "method",
            "expected_status",
            "interval",
            "timeout",
            "enabled",
          ],
          notifications: ["name", "recipient_id", "severities", "enabled"],
        } as Record<string, string[]>
      )[this.section] || []
    );
  }
  save() {
    let body: Row = {};
    for (const k of this.fields()) body[k] = this.draft[k];
    const endpoint =
      this.section === "agents" ? "agents/register" : this.endpoint;
    (this.editId
      ? this.api.http.patch<Row>(
          "/api/v1/" + endpoint + "/" + this.editId,
          body,
        )
      : this.api.post<Row>(endpoint, body)
    ).subscribe({
      next: (r) => {
        this.formOpen = false;
        if (r["token"]) this.credential.set(JSON.stringify(r, null, 2));
        this.notice.set("Saved successfully.");
        this.load();
      },
      error: (e) => this.fail(e),
    });
  }
  action(id: number, action: string) {
    this.api.post<Row>(this.endpoint + "/" + id + "/" + action, {}).subscribe({
      next: () => {
        this.notice.set("Action completed.");
        this.load();
      },
      error: (e) => this.fail(e),
    });
  }
  select(id: number) {
    this.api.select(String(id));
    this.router.navigateByUrl("/dashboard");
  }
  query() {
    if (!this.selectedAsset) return;
    this.api
      .get<
        Row[]
      >("metrics/series?asset_id=" + this.selectedAsset + "&hours=" + this.hours)
      .subscribe({
        next: (r) => {
          this.history.set(r);
          this.latest.set(r.length ? r[r.length - 1] : null);
        },
        error: (e) => this.fail(e),
      });
  }
  points(metric: string) {
    const rows = this.history();
    return rows
      .filter((r) => r[metric] != null)
      .map(
        (r, i) =>
          `${(i / Math.max(1, rows.length - 1)) * 700},${150 - Number(r[metric]) * 1.4}`,
      )
      .join(" ");
  }
  chartPath(metric: string) {
    const rows = this.history();
    if (!rows.length) return "";
    const first = Number(rows[0]["timestamp"]);
    const span = Math.max(
      1,
      Number(rows[rows.length - 1]["timestamp"]) - first,
    );
    let previous: number | null = null;
    return rows
      .map((r) => {
        const time = Number(r["timestamp"]);
        if (r[metric] == null) {
          previous = null;
          return "";
        }
        const command = previous === null || time - previous > 30 ? "M" : "L";
        previous = time;
        return `${command}${((time - first) / span) * 700},${150 - Number(r[metric]) * 1.4}`;
      })
      .join(" ");
  }
  stat(metric: string) {
    const v = this.history()
      .map((r) => r[metric])
      .filter((v) => v != null) as number[];
    return v.length
      ? `Min ${Math.min(...v).toFixed(1)} · Avg ${(v.reduce((a, b) => a + b, 0) / v.length).toFixed(1)} · Max ${Math.max(...v).toFixed(1)} · ${v.length} samples`
      : "No observations";
  }
  addRecipient(email: string) {
    this.api
      .post("notifications/recipients", { email, authorized: true })
      .subscribe({
        next: () =>
          this.notice.set(
            "Authorized recipient added. See API for recipient IDs.",
          ),
        error: (e) => this.fail(e),
      });
  }
  inspect(id: number) {
    this.api.get<Row>("notifications/local-inbox/" + id).subscribe({
      next: (r) => this.detail.set(r),
      error: (e) => this.fail(e),
    });
  }
  edit(row: Row) {
    this.create();
    this.editId = row["id"];
    this.draft = { ...row };
  }
  choices(field: string): string[] {
    return (
      (
        {
          type: [
            "Local computer",
            "Virtual machine",
            "Server",
            "Local application",
            "Local HTTP service",
          ],
          criticality: ["low", "medium", "high", "critical"],
          metric: [
            "cpu_percent",
            "memory_percent",
            "disk_percent",
            "agent_timeout",
            "service_unavailable",
          ],
          operator: [">", ">=", "<", "<="],
          severity: ["informational", "warning", "high", "critical"],
          method: ["GET", "HEAD"],
        } as Record<string, string[]>
      )[field] || []
    );
  }
  saveProfile() {
    this.api.http
      .patch("/api/v1/users/me", { name: this.settingsName })
      .subscribe({
        next: () => this.settingsMessage.set("Profile updated."),
        error: (e) => this.fail(e),
      });
  }
  saveOrganization() {
    this.api.http
      .patch("/api/v1/organizations/" + this.org(), { name: this.settingsName })
      .subscribe({
        next: () => this.settingsMessage.set("Organization updated."),
        error: (e) => this.fail(e),
      });
  }
  addMember() {
    this.api
      .post("organizations/" + this.org() + "/members", {
        email: this.memberEmail,
        role: this.memberRole,
      })
      .subscribe({
        next: () => this.settingsMessage.set("Local member added."),
        error: (e) => this.fail(e),
      });
  }
  saveTemplate() {
    this.api
      .post("notifications/templates", {
        name: this.templateName,
        text: this.templateText,
      })
      .subscribe({
        next: () =>
          this.settingsMessage.set(
            "Template saved. Select template_id on a notification policy through the API.",
          ),
        error: (e) => this.fail(e),
      });
  }
  previewTemplate() {
    this.templatePreview.set(
      this.templateText
        .replaceAll("{name}", "Example rule")
        .replaceAll("{severity}", "warning")
        .replaceAll("{event}", "opened"),
    );
  }
  ngOnDestroy() {
    this.sub?.unsubscribe();
  }
}
