import { Component } from "@angular/core";
import { RouterLink } from "@angular/router";
import { session } from "../../core/api";
@Component({
  standalone: true,
  imports: [RouterLink],
  templateUrl: "./landing.html",
  styleUrl: "./landing.css",
})
export class Landing {
  session = session;
}
