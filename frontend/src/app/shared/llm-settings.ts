import { Component, computed, inject, linkedSignal, signal } from '@angular/core';
import { Api } from '../core/api';
import { live } from '../core/live';
import type { LlmSettings as Settings } from '../core/models';
import { LoadState } from './load-state';
import { Notice } from './notice';

const KEY_LINE: Record<string, string> = {
  anthropic: 'ANTHROPIC_API_KEY=your-key',
  openai: 'OPENAI_API_KEY=your-key',
  compatible: 'COMPATIBLE_BASE_URL=http://localhost:11434/v1',
};

/** Which language model writes the answers. This page never sees or asks for a key. */
@Component({
  selector: 'app-llm-settings',
  imports: [LoadState, Notice],
  template: `
    <section class="glass card">
      <h2 class="font-semibold">Language model</h2>
      <p class="mt-1 text-sm text-soft">
        It writes the answers in AI Chat. The question and the passages found for it are sent to the
        provider you choose; whole documents are not.
      </p>
      @if (settings.data(); as s) {
        <form
          class="mt-5 grid items-end gap-4 sm:grid-cols-2"
          (submit)="$event.preventDefault(); save()"
        >
          <label class="block text-sm text-soft">
            Provider
            <select
              #providerBox
              class="field mt-1.5 w-full"
              (change)="provider.set(providerBox.value)"
            >
              @for (p of s.providers; track p.id) {
                <option [value]="p.id" [selected]="p.id === provider()">
                  {{ p.label }}{{ p.ready ? '' : ' (not set up)' }}
                </option>
              }
            </select>
          </label>
          @if (option()?.models?.length) {
            <label class="block text-sm text-soft">
              Model
              <select #modelBox class="field mt-1.5 w-full" (change)="model.set(modelBox.value)">
                @for (m of option()!.models; track m.id) {
                  <option [value]="m.id" [selected]="m.id === model()">{{ m.label }}</option>
                }
              </select>
            </label>
          } @else if (provider() !== 'demo') {
            <label class="block text-sm text-soft">
              Model name, as the provider writes it
              <input
                #nameBox
                class="field mt-1.5 w-full"
                maxlength="100"
                [value]="model()"
                (input)="model.set(nameBox.value)"
              />
            </label>
          }
          @if (option() && !option()!.ready) {
            <app-notice tone="warn" class="sm:col-span-2">
              Not set up yet. Add this line to <code class="font-mono">backend/.env</code> and
              restart the backend: <code class="font-mono">{{ keyLine() }}</code>
            </app-notice>
          }
          <div class="flex flex-wrap gap-2 sm:col-span-2">
            <button
              type="submit"
              class="btn btn-primary"
              [disabled]="!changed() || !option()?.ready || busy()"
            >
              Save
            </button>
            <button
              type="button"
              class="btn"
              [disabled]="s.demo || changed() || busy()"
              (click)="check()"
            >
              Test connection
            </button>
          </div>
        </form>
        @if (result(); as r) {
          <app-notice [tone]="r.tone" class="mt-4">{{ r.text }}</app-notice>
        }
      } @else {
        <app-load-state class="mt-4 block" [source]="settings" />
      }
    </section>
  `,
  host: { class: 'block' },
})
export class LlmSettings {
  private readonly api = inject(Api);
  protected readonly settings = live<Settings>(() => '/api/settings/llm');
  protected readonly provider = linkedSignal(() => this.settings.data()?.provider ?? 'demo');
  protected readonly option = computed(() =>
    this.settings.data()?.providers.find((p) => p.id === this.provider()),
  );
  protected readonly model = linkedSignal(() => {
    const saved = this.settings.data();
    if (saved?.provider === this.provider()) return saved.model;
    return this.option()?.models[0]?.id ?? '';
  });
  protected readonly changed = computed(() => {
    const saved = this.settings.data();
    return saved?.provider !== this.provider() || saved.model !== this.model();
  });
  protected readonly keyLine = computed(() => KEY_LINE[this.provider()]);
  protected readonly busy = signal(false);
  protected readonly result = signal<{ tone: 'info' | 'bad'; text: string } | null>(null);

  protected save() {
    return this.run(() => this.api.setLlm(this.provider(), this.model()), 'Saved.');
  }

  protected check() {
    return this.run(
      () => this.api.checkLlm(),
      'It works: the provider accepted the key and model.',
    );
  }

  private async run(action: () => Promise<unknown>, success: string) {
    this.busy.set(true);
    this.result.set(null);
    try {
      await action();
      this.result.set({ tone: 'info', text: success });
    } catch (error) {
      this.result.set({ tone: 'bad', text: (error as Error).message });
    }
    this.busy.set(false);
  }
}
