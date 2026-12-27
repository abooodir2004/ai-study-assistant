import { Component, computed, input } from '@angular/core';

/** The first numbers of a real vector, as bars: up is positive, down is negative. */
@Component({
  selector: 'app-vector',
  template: `
    <div class="flex items-center gap-3">
      <svg viewBox="0 0 64 24" class="h-6 w-16 shrink-0" aria-hidden="true">
        <line x1="0" x2="64" y1="12" y2="12" class="stroke-line" />
        @for (bar of bars(); track $index) {
          <rect
            [attr.x]="$index * 8 + 1"
            [attr.y]="bar.y"
            [attr.height]="bar.height"
            width="6"
            [class]="bar.positive ? 'fill-primary' : 'fill-accent'"
          />
        }
      </svg>
      <p class="min-w-0 font-mono text-caption wrap-anywhere text-muted">
        [{{ numbers() }}, …] first {{ start().length }} of {{ dimensions() }} numbers
      </p>
    </div>
  `,
  host: { class: 'block' },
})
export class Vector {
  readonly start = input.required<number[]>();
  readonly dimensions = input.required<number>();

  protected readonly numbers = computed(() =>
    this.start()
      .map((n) => n.toFixed(3))
      .join(', '),
  );
  protected readonly bars = computed(() => {
    const largest = Math.max(...this.start().map(Math.abs), 1e-9);
    return this.start().map((n) => {
      const height = (Math.abs(n) / largest) * 11;
      return { positive: n >= 0, height, y: n >= 0 ? 12 - height : 12 };
    });
  });
}
