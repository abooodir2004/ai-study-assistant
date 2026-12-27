import { Component, computed, input, linkedSignal, signal } from '@angular/core';
import { LucideChevronLeft, LucideChevronRight } from '@lucide/angular';
import { PluralPipe } from '../core/format';
import { live } from '../core/live';
import type { PageText, StudyDocument } from '../core/models';
import { LoadState } from './load-state';

type View = 'clean' | 'raw' | 'both';

/**
 * Shows the extracted text one page at a time, before and after cleaning.
 * {{ }} escapes the text, so markup inside a document is shown and never executed.
 */
@Component({
  selector: 'app-text-preview',
  imports: [LoadState, LucideChevronLeft, LucideChevronRight, PluralPipe],
  templateUrl: './text-preview.html',
})
export class TextPreview {
  readonly document = input.required<StudyDocument>();

  /** The page to open first, for example from a citation. */
  readonly start = input(1);

  protected readonly number = linkedSignal(() => this.clamp(this.start()));
  protected readonly view = signal<View>('clean');
  protected readonly views: { key: View; label: string }[] = [
    { key: 'clean', label: 'Cleaned' },
    { key: 'raw', label: 'Raw' },
    { key: 'both', label: 'Compare' },
  ];
  protected readonly pages = live<{ total: number; items: PageText[] }>(
    () => `/api/documents/${this.document().id}/pages?offset=${this.number() - 1}&limit=1`,
  );
  protected readonly page = computed(() => this.pages.data()?.items[0]);
  protected readonly panels = computed(() => {
    const page = this.page();
    if (!page) return [];
    const raw = { label: 'Raw, as the parser returned it', text: page.raw_text };
    const clean = { label: 'Cleaned, as search uses it', text: page.clean_text };
    return { raw: [raw], clean: [clean], both: [raw, clean] }[this.view()];
  });

  protected goTo(wanted: number) {
    this.number.set(this.clamp(wanted));
  }

  private clamp(wanted: number) {
    return Math.min(Math.max(Math.trunc(wanted) || 1, 1), this.document().page_count);
  }
}
