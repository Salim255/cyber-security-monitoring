import { Injectable, inject, signal } from "@angular/core";
import { HttpClient, HttpInterceptorFn } from "@angular/common/http";
import { catchError, throwError } from "rxjs";
import { Router } from "@angular/router";
export const session = signal(sessionStorage.getItem("token") || "");
export const organization = signal(
  sessionStorage.getItem("organization") || "",
);
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const router = inject(Router);
  return next(
    req.clone({
      setHeaders: {
        ...(session() ? { Authorization: `Bearer ${session()}` } : {}),
        ...(organization() ? { "X-Organization-Id": organization() } : {}),
      },
    }),
  ).pipe(
    catchError((error) => {
      if (error.status === 401 && session()) {
        session.set("");
        organization.set("");
        sessionStorage.clear();
        router.navigateByUrl("/login");
      }
      return throwError(() => error);
    }),
  );
};
@Injectable({ providedIn: "root" })
export class Api {
  http = inject(HttpClient);
  router = inject(Router);
  get<T>(path: string) {
    return this.http.get<T>("/api/v1/" + path);
  }
  post<T>(path: string, body: unknown) {
    return this.http.post<T>("/api/v1/" + path, body);
  }
  select(id: string) {
    organization.set(id);
    sessionStorage.setItem("organization", id);
  }
  logout() {
    this.post("auth/logout", {}).subscribe({
      next: () => this.clear(),
      error: () => this.clear(),
    });
  }
  clear() {
    session.set("");
    organization.set("");
    sessionStorage.clear();
    this.router.navigateByUrl("/login");
  }
}
