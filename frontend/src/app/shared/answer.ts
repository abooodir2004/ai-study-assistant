import { Component, computed, type ElementRef, input, signal, viewChild } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LucideChevronDown, LucideLoaderCircle } from '@lucide/angular';
import { DurationPipe, PluralPipe } from '../core/format';
import type { Message } from '../core/models';
import { AnswerText } from './answer-text';
import { Notice } from './notice';
import { Vector } from './vector';

const STEPS: Record<string, { label: string; next: string }> = {
  query: { label: 'Prepare the question', next: 'Turning the question into numbers' },
  embed: { label: 'Embed the question', next: 'Searching your documents' },
  search: { label: 'Search the vectors', next: 'Reading the passages' },
  context: { label: 'Build the prompt', next: 'The model is thinking' },
  generate: { label: 'Write the answer', next: 'Checking the citations' },
  citations: { label: 'Check the citations', next: 'Saving' },
  error: { label: 'Error', next: '' },
};

/**
 * One answer. What was found in the documents and what was written about it are kept in
 * separate boxes, so it is always clear which is which.
 */
@Component({
  selector: 'app-answer',
  imports: [
    AnswerText,
    DurationPipe,
    LucideChevronDown,
    LucideLoaderCircle,
    Notice,
    PluralPipe,
    RouterLink,
    Vector,
  ],
  templateUrl: './answer.html',
})
export class Answer {
  readonly message = input.required<Message>();
  readonly running = input(false);
  readonly error = input<string | null>(null);

  private readonly box = viewChild<ElementRef<HTMLElement>>('box');
  protected readonly sourcesOpen = signal(false);
  protected readonly highlighted = signal<number | null>(null);

  protected readonly failure = computed(
    () => this.error() ?? this.message().steps.find((s) => s.stage === 'error')?.detail,
  );
  protected readonly activity = computed(() => {
    const last = this.message().steps.at(-1);
    return last ? (STEPS[last.stage]?.next ?? 'Working') : 'Preparing the question';
  });
  protected readonly author = computed(() => {
    const { provider, model } = this.message();
    if (!provider) return 'Answer';
    return provider === 'demo' ? 'Demo answer, copied sentences' : `Written by ${model}`;
  });
  protected readonly used = computed(() => this.message().sources.filter((s) => s.used));
  protected readonly weak = computed(() => this.message().sources.filter((s) => !s.used));
  protected readonly steps = computed(() =>
    this.message().steps.map((s) => ({ ...s, label: STEPS[s.stage]?.label ?? s.stage })),
  );
  protected readonly usage = computed(() => {
    const calls = this.message().calls;
    if (!calls.length) return null;
    const sum = (pick: (c: Message['calls'][number]) => number) =>
      calls.reduce((total, call) => total + pick(call), 0);
    const known = calls.every((c) => c.cost_usd !== null);
    return {
      tokens: sum((c) => c.input_tokens + c.output_tokens),
      cost: known ? `about $${sum((c) => c.cost_usd!).toFixed(4)}` : 'price unknown',
      time: sum((c) => c.latency_ms),
    };
  });

  protected show(number: number) {
    this.sourcesOpen.set(true);
    this.highlighted.set(number);
    setTimeout(() =>
      this.box()
        ?.nativeElement.querySelector(`[data-number="${number}"]`)
        ?.scrollIntoView({ block: 'center', behavior: 'smooth' }),
    );
  }
}
