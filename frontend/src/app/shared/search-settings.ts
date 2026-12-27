import { Component, computed, inject, linkedSignal, signal } from '@angular/core';
import { Api } from '../core/api';
import { PluralPipe } from '../core/format';
import { live } from '../core/live';
import type { ChunkStrategy, SearchSettings as Settings } from '../core/models';
import { LoadState } from './load-state';
import { Notice } from './notice';

/** Chunking and retrieval settings, each with what it changes in practice. */
@Component({
  selector: 'app-search-settings',
  imports: [LoadState, Notice, PluralPipe],
  templateUrl: './search-settings.html',
  host: { class: 'block' },
})
export class SearchSettings {
  private readonly api = inject(Api);
  protected readonly settings = live<Settings>(
    () => '/api/settings/search',
    (s) => s.indexing > 0,
  );

  protected readonly strategy = linkedSignal<ChunkStrategy>(
    () => this.settings.data()?.chunking.strategy ?? 'sentence',
  );
  protected readonly size = linkedSignal(() => this.settings.data()?.chunking.chunk_size ?? 200);
  protected readonly wantedOverlap = linkedSignal(
    () => this.settings.data()?.chunking.chunk_overlap ?? 40,
  );
  protected readonly maxOverlap = computed(() => Math.min(Math.floor(this.size() / 2), 120));
  protected readonly overlap = computed(() => Math.min(this.wantedOverlap(), this.maxOverlap()));
  protected readonly topK = linkedSignal(() => this.settings.data()?.retrieval.top_k ?? 5);
  protected readonly minScore = linkedSignal(
    () => this.settings.data()?.retrieval.min_score ?? 0.2,
  );

  protected readonly chunkingChanged = computed(() => {
    const c = this.settings.data()?.chunking;
    return (
      !!c &&
      (c.strategy !== this.strategy() ||
        c.chunk_size !== this.size() ||
        c.chunk_overlap !== this.overlap())
    );
  });
  protected readonly retrievalChanged = computed(() => {
    const r = this.settings.data()?.retrieval;
    return !!r && (r.top_k !== this.topK() || r.min_score !== this.minScore());
  });
  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);

  protected saveChunking() {
    return this.run(async () => {
      await this.api.setChunking({
        strategy: this.strategy(),
        chunk_size: this.size(),
        chunk_overlap: this.overlap(),
      });
      await this.api.reindex();
    });
  }

  protected saveRetrieval() {
    return this.run(() =>
      this.api.setRetrieval({ top_k: this.topK(), min_score: this.minScore() }),
    );
  }

  protected reindex() {
    return this.run(() => this.api.reindex());
  }

  private async run(action: () => Promise<unknown>) {
    this.busy.set(true);
    this.error.set(null);
    await action().catch((error: Error) => this.error.set(error.message));
    this.busy.set(false);
  }
}
