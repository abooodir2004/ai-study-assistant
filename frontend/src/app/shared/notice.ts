import { Component, computed, input } from '@angular/core';

const STYLES = {
  info: 'border-line bg-raised/50 text-soft',
  warn: 'border-warn/35 bg-warn/8 text-warn',
  bad: 'border-bad/35 bg-bad/8 text-bad',
};

@Component({
  selector: 'app-notice',
  template: `<div [class]="style()" [attr.role]="tone() === 'bad' ? 'alert' : null">
    <ng-content />
  </div>`,
  host: { class: 'block' },
})
export class Notice {
  readonly tone = input<keyof typeof STYLES>('info');
  protected readonly style = computed(
    () => `rounded-xl border px-4 py-3 text-sm ${STYLES[this.tone()]}`,
  );
}
