import {
  afterNextRender,
  Component,
  Directive,
  type ElementRef,
  input,
  linkedSignal,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { LucideLoaderCircle } from '@lucide/angular';
import { Notice } from './notice';

/** Built on the browser's own <dialog>, which handles focus, Escape and screen readers. */
@Component({
  selector: 'app-dialog',
  template: `
    <dialog
      #element
      [attr.aria-label]="heading()"
      (cancel)="$event.preventDefault(); closed.emit()"
      (click)="closeOnBackdrop($event)"
      class="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-2xl border border-line bg-panel p-0 text-ink shadow-2xl"
    >
      <div class="p-6">
        <h2 class="mb-4 text-lg font-semibold">{{ heading() }}</h2>
        <ng-content />
      </div>
    </dialog>
  `,
})
export class Dialog {
  readonly heading = input.required<string>();
  readonly closed = output();
  private readonly element = viewChild.required<ElementRef<HTMLDialogElement>>('element');

  constructor() {
    afterNextRender(() => this.element().nativeElement.showModal());
  }

  /**
   * A method, not an expression in the template: Angular calls preventDefault() when a
   * template listener returns false, and that would cancel every submit inside the dialog.
   */
  protected closeOnBackdrop(event: Event): void {
    if (event.target === this.element().nativeElement) this.closed.emit();
  }
}

/** Runs an action, keeps the dialog open if it fails, and closes it if it works. */
@Directive()
abstract class ActionDialog {
  readonly closed = output();
  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);

  protected async run(action: () => Promise<unknown>) {
    this.busy.set(true);
    this.error.set(null);
    try {
      await action();
      this.closed.emit();
    } catch (error) {
      this.error.set((error as Error).message);
      this.busy.set(false);
    }
  }
}

@Component({
  selector: 'app-name-dialog',
  imports: [Dialog, LucideLoaderCircle, Notice],
  template: `
    <app-dialog [heading]="heading()" (closed)="closed.emit()">
      <form class="space-y-4" (submit)="submit($event)">
        <label class="block text-sm text-soft">
          {{ label() }}
          <input
            #field
            autofocus
            required
            [maxLength]="maxLength()"
            [value]="name()"
            (input)="name.set(field.value)"
            class="field mt-1.5 w-full"
          />
        </label>
        @if (error(); as message) {
          <app-notice tone="bad">{{ message }}</app-notice>
        }
        <div class="flex justify-end gap-2">
          <button type="button" class="btn" (click)="closed.emit()">Cancel</button>
          <button type="submit" class="btn btn-primary" [disabled]="busy() || !name().trim()">
            @if (busy()) {
              <svg lucideLoaderCircle size="16" class="animate-spin"></svg>
            }
            {{ submitLabel() }}
          </button>
        </div>
      </form>
    </app-dialog>
  `,
})
export class NameDialog extends ActionDialog {
  readonly heading = input.required<string>();
  readonly label = input('Name');
  readonly initial = input('');
  readonly maxLength = input(200);
  readonly submitLabel = input.required<string>();
  readonly action = input.required<(name: string) => Promise<unknown>>();

  protected readonly name = linkedSignal(() => this.initial());

  protected submit(event: Event) {
    event.preventDefault();
    this.run(() => this.action()(this.name().trim()));
  }
}

@Component({
  selector: 'app-confirm-dialog',
  imports: [Dialog, LucideLoaderCircle, Notice],
  template: `
    <app-dialog [heading]="heading()" (closed)="closed.emit()">
      <div class="space-y-4">
        <p class="text-sm text-soft"><ng-content /></p>
        @if (error(); as message) {
          <app-notice tone="bad">{{ message }}</app-notice>
        }
        <div class="flex justify-end gap-2">
          <button type="button" autofocus class="btn" (click)="closed.emit()">Cancel</button>
          <button type="button" class="btn btn-danger" [disabled]="busy()" (click)="run(action())">
            @if (busy()) {
              <svg lucideLoaderCircle size="16" class="animate-spin"></svg>
            }
            {{ confirmLabel() }}
          </button>
        </div>
      </div>
    </app-dialog>
  `,
})
export class ConfirmDialog extends ActionDialog {
  readonly heading = input.required<string>();
  readonly confirmLabel = input.required<string>();
  readonly action = input.required<() => Promise<unknown>>();
}
