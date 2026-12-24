import { Component, computed, inject, input, linkedSignal, output, signal } from '@angular/core';
import {
  LucideCircleAlert,
  LucideCircleCheck,
  LucideCloudUpload,
  LucideLoaderCircle,
} from '@lucide/angular';
import { Api } from '../core/api';
import { FileSizePipe } from '../core/format';
import { live } from '../core/live';
import type { Folder, SystemInfo } from '../core/models';
import { Dialog } from './dialog';

interface Item {
  file: File;
  state: 'sending' | 'done' | 'refused';
  reason?: string;
}

@Component({
  selector: 'app-upload-dialog',
  imports: [
    Dialog,
    FileSizePipe,
    LucideCircleAlert,
    LucideCircleCheck,
    LucideCloudUpload,
    LucideLoaderCircle,
  ],
  templateUrl: './upload-dialog.html',
})
export class UploadDialog {
  readonly folder = input<string | null>(null);
  readonly closed = output();

  private readonly api = inject(Api);
  private readonly system = live<SystemInfo>(() => '/api/system');
  protected readonly folders = live<Folder[]>(() => '/api/folders');
  protected readonly target = linkedSignal(() => this.folder() ?? '');
  protected readonly limitMb = computed(() => this.system.data()?.max_upload_mb ?? 50);
  protected readonly items = signal<Item[]>([]);
  protected readonly dragging = signal(false);
  protected readonly busy = computed(() => this.items().some((i) => i.state === 'sending'));

  protected drop(event: DragEvent) {
    event.preventDefault();
    this.dragging.set(false);
    if (!this.busy()) this.add(event.dataTransfer?.files);
  }

  protected choose(input: HTMLInputElement) {
    this.add(input.files);
    input.value = ''; // so that choosing the same file again still counts as a change
  }

  /** One request per file, so each file gets its own result and a failure stays local. */
  private async add(files: FileList | null | undefined) {
    const chosen = [...(files ?? [])];
    this.items.update((all) => [
      ...all,
      ...chosen.map((file) => ({ file, state: 'sending' as const })),
    ]);
    for (const file of chosen) {
      const reason = await this.send(file);
      const result = { file, reason, state: reason ? ('refused' as const) : ('done' as const) };
      this.items.update((all) => all.map((item) => (item.file === file ? result : item)));
    }
  }

  /** Returns why the file was refused, or undefined when it was accepted. */
  private async send(file: File): Promise<string | undefined> {
    if (file.size > this.limitMb() * 1024 ** 2) {
      return `The file is larger than ${this.limitMb()} MB.`;
    }
    try {
      return (await this.api.upload(file, this.target() || null)).rejected[0]?.reason;
    } catch (error) {
      return (error as Error).message;
    }
  }
}
