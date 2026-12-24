import { Component, input } from '@angular/core';

@Component({
  selector: 'app-file-type',
  template: '{{ type() }}',
  host: {
    'aria-hidden': 'true',
    class:
      'grid size-10 shrink-0 place-items-center rounded-lg border border-line bg-void font-mono text-micro font-semibold text-highlight uppercase',
  },
})
export class FileType {
  readonly type = input.required<string>();
}
