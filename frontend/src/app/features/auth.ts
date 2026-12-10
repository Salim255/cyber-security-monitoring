import { Component, inject, signal } from "@angular/core";
import {
  FormControl,
  FormGroup,
  ReactiveFormsModule,
  Validators,
} from "@angular/forms";
import { Router, RouterLink } from "@angular/router";
import { Api, session, organization } from "../core/api";
@Component({
  standalone: true,
  imports: [ReactiveFormsModule, RouterLink],
  template: `<div class="auth">
    <div class="auth-card">
      <a class="eyebrow" routerLink="/">← SENTINEL / LOCAL OPERATIONS</a>
      <h1>{{ register ? "Create your account" : "Welcome back" }}</h1>
      <p class="muted">Your infrastructure. Your data. On this machine.</p>
      <form [formGroup]="form" (ngSubmit)="submit()">
        @if (register) {
          <label
            >Name<input formControlName="name" autocomplete="name"
          /></label>
        }
        <label
          >Email<input
            type="email"
            formControlName="email"
            autocomplete="username" /></label
        ><label
          >{{ register ? "Password · minimum 12 characters" : "Password"
          }}<input
            type="password"
            formControlName="password"
            [autocomplete]="
              register ? 'new-password' : 'current-password'
            " /></label
        ><button class="primary" [disabled]="form.invalid || busy()">
          {{
            busy() ? "Please wait…" : register ? "Create account" : "Sign in"
          }}
        </button>
      </form>
      @if (error()) {
        <p role="alert" class="error">{{ error() }}</p>
      }
      <a [routerLink]="register ? '/login' : '/register'">{{
        register ? "Already registered? Sign in" : "Create a local account"
      }}</a>
      <p class="muted small">
        No external account or internet connection required.
      </p>
    </div>
  </div>`,
  styleUrl: "./auth.css",
})
export class Auth {
  api = inject(Api);
  router = inject(Router);
  register = this.router.url === "/register";
  error = signal("");
  busy = signal(false);
  form = new FormGroup({
    email: new FormControl("", {
      nonNullable: true,
      validators: [Validators.required, Validators.email],
    }),
    password: new FormControl("", {
      nonNullable: true,
      validators: [
        Validators.minLength(this.register ? 12 : 1),
        Validators.required,
      ],
    }),
    name: new FormControl("", { nonNullable: true }),
  });
  submit() {
    this.busy.set(true);
    this.error.set("");
    this.api
      .post<{
        token: string;
      }>(
        this.register ? "auth/register" : "auth/login",
        this.form.getRawValue(),
      )
      .subscribe({
        next: (r) => {
          if (this.register) {
            this.busy.set(false);
            this.router.navigateByUrl("/login");
          } else {
            session.set(r.token);
            sessionStorage.setItem("token", r.token);
            this.api
              .get<{ id: number; name: string }[]>("organizations")
              .subscribe({
                next: (organizations) => {
                  this.busy.set(false);
                  const current =
                    organizations.find(
                      (o) => String(o.id) === organization(),
                    ) ?? organizations[0];
                  if (current) {
                    this.api.select(String(current.id));
                    this.router.navigateByUrl("/dashboard");
                  } else {
                    organization.set("");
                    sessionStorage.removeItem("organization");
                    this.router.navigateByUrl("/organizations");
                  }
                },
                error: () => {
                  this.busy.set(false);
                  this.router.navigateByUrl("/organizations");
                },
              });
          }
        },
        error: (e) => {
          this.busy.set(false);
          this.error.set(
            typeof e.error?.detail === "string"
              ? e.error.detail
              : "Check your details and try again.",
          );
        },
      });
  }
}
