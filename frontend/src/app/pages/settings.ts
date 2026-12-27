import { Component, computed } from '@angular/core';
import { live } from '../core/live';
import type { SystemInfo } from '../core/models';
import { LlmSettings } from '../shared/llm-settings';
import { LoadState } from '../shared/load-state';
import { Notice } from '../shared/notice';
import { SearchSettings } from '../shared/search-settings';

@Component({
  selector: 'app-settings',
  imports: [LlmSettings, LoadState, Notice, SearchSettings],
  template: `
    <header class="mb-6">
      <h1 class="page-title">Settings</h1>
      <p class="mt-1 text-sm text-soft">
        The AI model, the search, and how this installation is configured.
      </p>
    </header>
    <div class="mb-5 space-y-5">
      <app-llm-settings />
      <app-search-settings />
    </div>
    @if (system.data(); as s) {
      <div class="grid grid-cols-1 gap-5 lg:grid-cols-2">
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
