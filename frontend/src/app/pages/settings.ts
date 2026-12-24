import { Component, computed } from '@angular/core';
import { live } from '../core/live';
import type { SystemInfo } from '../core/models';
import { LoadState } from '../shared/load-state';
import { Notice } from '../shared/notice';

@Component({
  selector: 'app-settings',
  imports: [LoadState, Notice],
  template: `
    <header class="mb-6">
      <h1 class="text-2xl font-semibold tracking-tight sm:text-3xl">Settings</h1>
      <p class="mt-1 text-sm text-soft">How this installation is configured right now.</p>
    </header>
    @if (system.data(); as s) {
      <div class="grid gap-5 lg:grid-cols-2">
        <section class="glass card">
          <h2 class="mb-2 font-semibold">Uploads and storage</h2>
          <dl class="divide-y divide-line/50 text-sm">
            @for (row of rows(); track row.label) {
              <div class="flex justify-between gap-4 py-2.5">
                <dt class="text-soft">{{ row.label }}</dt>
                <dd>{{ row.value }}</dd>
              </div>
            }
          </dl>
          <p class="mt-4 text-xs text-muted">
            Change these in <code class="font-mono">backend/.env</code>, then restart the backend.
          </p>
        </section>
        <section class="glass card">
          <h2 class="mb-4 font-semibold">Scanned pages (OCR)</h2>
          <app-notice [tone]="s.ocr_available ? 'info' : 'warn'">{{ s.ocr_detail }}</app-notice>
          @if (!s.ocr_available) {
            <p class="mt-3 text-sm text-soft">
              Everything else works without it. The README explains how to install Tesseract.
            </p>
          }
        </section>
        <section class="glass card lg:col-span-2">
          <h2 class="mb-2 font-semibold">AI provider</h2>
          <p class="text-sm text-soft">
            Choosing Claude, OpenAI or another provider arrives in Phase 2. Keys will be stored by
            the backend and never sent to this page.
          </p>
        </section>
      </div>
    } @else {
      <app-load-state [source]="system" />
    }
  `,
})
export class Settings {
  protected readonly system = live<SystemInfo>(() => '/api/system');
  protected readonly rows = computed(() => {
    const s = this.system.data();
    if (!s) return [];
    return [
      { label: 'File types', value: s.supported_types.join(', ').toUpperCase() },
      { label: 'Largest file', value: `${s.max_upload_mb} MB` },
      { label: 'Longest PDF', value: `${s.max_pages_per_document} pages` },
      { label: 'Database', value: s.database === 'sqlite' ? 'SQLite' : s.database },
    ];
  });
}
