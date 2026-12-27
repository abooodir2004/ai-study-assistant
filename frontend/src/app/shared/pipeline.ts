import { Component, computed, input, signal } from '@angular/core';
import {
  LucideBoxes,
  LucideCheck,
  LucideDynamicIcon,
  LucideEraser,
  LucideFileSearch,
  type LucideIcon,
  LucideScissors,
  LucideSearch,
  LucideTags,
  LucideWaypoints,
  LucideX,
} from '@lucide/angular';
import { DurationPipe } from '../core/format';
import type { Step } from '../core/models';

const STAGES: { key: string; label: string; icon: LucideIcon; what: string; why: string }[] = [
  {
    key: 'extract',
    label: 'Extract text',
    icon: LucideFileSearch,
    what: 'A parser opens the file and reads its text one page at a time. Scanned pages go through OCR.',
    why: 'A PDF stores positions of letters, not sentences. Language models need plain text.',
  },
  {
    key: 'clean',
    label: 'Clean text',
    icon: LucideEraser,
    what: 'Broken words are joined, extra spaces removed and repeated headers or footers dropped.',
    why: 'Noise repeated on every page would make unrelated passages look alike to a search engine.',
  },
  {
    key: 'chunk',
    label: 'Split into chunks',
    icon: LucideScissors,
    what: 'The text is cut into short, slightly overlapping passages. A chunk never crosses a page border.',
    why: 'Searching small passages finds the exact paragraph instead of a whole book.',
  },
  {
    key: 'metadata',
    label: 'Attach metadata',
    icon: LucideTags,
    what: 'Every chunk is labelled with its document and page number.',
    why: 'This label is what makes a citation such as "page 12" possible.',
  },
  {
    key: 'embed',
    label: 'Create embeddings',
    icon: LucideWaypoints,
    what: 'A model turns each chunk into a list of numbers that represents its meaning.',
    why: 'Numbers can be compared, so "car" and "automobile" can match.',
  },
  {
    key: 'store',
    label: 'Store vectors',
    icon: LucideBoxes,
    what: 'The vectors are saved in a vector database.',
    why: 'It finds the nearest vectors quickly, even among very many.',
  },
  {
    key: 'search',
    label: 'Searchable',
    icon: LucideSearch,
    what: 'A test search checks that the document can be found.',
    why: 'This is the retrieval half of Retrieval-Augmented Generation.',
  },
];

const CIRCLE = {
  done: 'border-primary text-primary shadow-glow-primary',
  running: 'animate-pulse border-highlight text-highlight',
  failed: 'border-bad text-bad',
  pending: 'border-line text-soft',
  'not run': 'border-dashed border-line text-muted',
};

/**
 * The processing pipeline, stage by stage.
 * Statuses, durations and details are measurements from the backend. A stage without a
 * measurement is drawn dashed and never shown as done.
 */
@Component({
  selector: 'app-pipeline',
  imports: [DurationPipe, LucideDynamicIcon],
  templateUrl: './pipeline.html',
})
export class Pipeline {
  readonly steps = input.required<Step[]>();
  protected readonly selected = signal('extract');

  protected readonly stages = computed(() =>
    STAGES.map((stage) => {
      const step = this.steps().find((s) => s.stage === stage.key);
      const status = step?.status ?? 'not run';
      const icon = status === 'done' ? LucideCheck : status === 'failed' ? LucideX : stage.icon;
      return { ...stage, step, status, icon, circle: CIRCLE[status] };
    }),
  );
  protected readonly current = computed(() =>
    this.stages().find((s) => s.key === this.selected())!,
  );
}
