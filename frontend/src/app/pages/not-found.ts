import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-not-found',
  imports: [RouterLink],
  template: `
    <section class="glass card py-12! text-center">
      <h1 class="mb-3 font-medium">This page does not exist</h1>
      <a routerLink="/" class="link">Go to the dashboard</a>
    </section>
  `,
})
export class NotFound {}
