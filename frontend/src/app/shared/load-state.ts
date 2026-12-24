import { Component, input } from '@angular/core';
import type { Live } from '../core/live';

/** Shown until data arrives: a skeleton, or the reason and a retry button. */
@Component({
  selector: 'app-load-state',
  template: `
    @if (source().error(); as error) {
      <section class="glass card text-center" role="alert">
        <p class="font-medium">This could not be loaded</p>
        <p class="mt-2 mb-4 text-sm text-soft">{{ error }}</p>
        <button type="button" class="btn" (click)="source().reload()">Try again</button>
      </section>
    } @else {
      <div role="status" aria-label="Loading" class="space-y-4">
        <div class="h-28 animate-pulse rounded-2xl bg-raised/50"></div>
        <div class="h-44 animate-pulse rounded-2xl bg-raised/50"></div>
      </div>
    }
  `,
})
export class LoadState {
  readonly source = input.required<Live<unknown>>();
}
