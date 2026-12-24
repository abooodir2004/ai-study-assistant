import { Component, computed, input } from '@angular/core';
import {
  LucideCircleAlert,
  LucideCircleCheck,
  LucideClock3,
  LucideDynamicIcon,
  LucideLoaderCircle,
} from '@lucide/angular';
import type { DocumentStatus } from '../core/models';

const LOOK = {
  queued: { label: 'Queued', icon: LucideClock3, style: 'text-soft' },
  processing: { label: 'Processing', icon: LucideLoaderCircle, style: 'text-highlight' },
  ready: { label: 'Text ready', icon: LucideCircleCheck, style: 'text-good' },
  failed: { label: 'Failed', icon: LucideCircleAlert, style: 'text-bad' },
};

@Component({
  selector: 'app-status-badge',
  imports: [LucideDynamicIcon],
  template: `
    <span [class]="'inline-flex items-center gap-1.5 text-xs whitespace-nowrap ' + look().style">
      <svg
        [lucideIcon]="look().icon"
        size="14"
        [class.animate-spin]="status() === 'processing'"
      ></svg>
      {{ look().label }}
    </span>
  `,
})
export class StatusBadge {
  readonly status = input.required<DocumentStatus>();
  protected readonly look = computed(() => LOOK[this.status()]);
}
