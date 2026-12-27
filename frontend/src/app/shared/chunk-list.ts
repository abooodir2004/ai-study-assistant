import { Component, computed, input, linkedSignal } from '@angular/core';
import { PluralPipe } from '../core/format';
import { live } from '../core/live';
import type { Chunk, DocumentIndex, StudyDocument } from '../core/models';
import { LoadState } from './load-state';
import { Vector } from './vector';

const STEP = 5;

/** The passages search works with, and the start of each vector, read from the database. */
@Component({
  selector: 'app-chunk-list',
  imports: [LoadState, PluralPipe, Vector],
  template: `
    <section class="glass card">
      <h2 class="font-semibold">Chunks and vectors</h2>
      <p class="mt-1 mb-4 text-sm text-soft">
        Search compares your question with these {{ index().chunk_count | plural: 'passage' }}, not
        with the whole document. {{ how() }}
      </p>
      @if (chunks.data(); as list) {
        <ol class="space-y-3">
          @for (chunk of list.items; track chunk.position) {
            <li class="rounded-xl border border-line/60 bg-void/50 p-4">
              <p class="mb-2 flex flex-wrap gap-x-4 text-xs text-muted">
                <span class="text-ink">Chunk {{ chunk.position + 1 }}</span>
                <span>{{ document().unit }} {{ chunk.page_number }}</span>
                <span>{{ chunk.token_count | plural: 'token' }}</span>
              </p>
              <p class="line-clamp-3 text-sm wrap-anywhere text-soft" dir="auto">
                {{ chunk.text }}
              </p>
              <app-vector
                class="mt-3"
                [start]="chunk.vector_start"
                [dimensions]="index().dimensions"
              />
            </li>
          }
        </ol>
        @if (list.total > list.items.length) {
          <button type="button" class="btn mt-4" (click)="shown.set(shown() + 20)">
            Show more ({{ list.total - list.items.length }} left)
          </button>
        }
      } @else {
        <app-load-state [source]="chunks" />
      }
    </section>
  `,
})
export class ChunkList {
  readonly document = input.required<StudyDocument>();
  readonly index = input.required<DocumentIndex>();

  protected readonly shown = linkedSignal({
    source: () => this.document().id,
    computation: () => STEP,
  });
  protected readonly chunks = live<{ total: number; items: Chunk[] }>(
    () => `/api/documents/${this.document().id}/chunks?limit=${Math.min(this.shown(), 100)}`,
  );
  protected readonly how = computed(() => {
    const i = this.index();
    const unit = i.strategy === 'sentence' ? 'whole sentences' : 'fixed pieces';
    return `Made from ${unit}, at most ${i.chunk_size} tokens each, with up to ${i.chunk_overlap} repeated.`;
  });
}
