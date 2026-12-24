import { Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LucideDynamicIcon } from '@lucide/angular';
import type { NavItem } from '../core/nav';

/** Honest placeholder for features of later phases. */
@Component({
  selector: 'app-planned',
  imports: [LucideDynamicIcon, RouterLink],
  template: `
    <header class="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 class="text-2xl font-semibold tracking-tight sm:text-3xl">{{ item().label }}</h1>
        <p class="mt-1 text-sm text-soft">{{ plan().summary }}</p>
      </div>
      <span class="tag">Arrives in Phase {{ item().phase }}</span>
    </header>
    <div class="grid gap-5 lg:grid-cols-2">
      <section class="glass card">
        <h2 class="mb-4 flex items-center gap-3 font-semibold">
          <svg [lucideIcon]="item().icon" size="20" class="text-violet"></svg> What it will do
        </h2>
        <ul class="list-disc space-y-2 pl-5 text-sm text-soft marker:text-blue">
          @for (feature of plan().features; track feature) {
            <li>{{ feature }}</li>
          }
        </ul>
      </section>
      <section class="glass card">
        <h2 class="mb-4 font-semibold">What you will learn</h2>
        <ul class="flex flex-wrap gap-2">
          @for (concept of plan().concepts; track concept) {
            <li class="rounded-lg border border-line bg-void/50 px-3 py-1.5 text-sm text-soft">
              {{ concept }}
            </li>
          }
        </ul>
      </section>
    </div>
    <p class="mt-6 text-sm text-muted">
      This page is a plan, not a working feature yet. You can use
      <a routerLink="/documents" class="link">My Documents</a> now.
    </p>
  `,
})
export class Planned {
  /** Comes from the route's data in app.routes.ts */
  readonly item = input.required<NavItem>();
  protected readonly plan = computed(() => this.item().plan!);
}
