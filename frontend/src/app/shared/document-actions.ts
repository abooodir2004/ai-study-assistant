import { Component, computed, inject, input, output, signal } from '@angular/core';
import { LucidePencil, LucideRotateCw, LucideTrash2 } from '@lucide/angular';
import { Api } from '../core/api';
import { isActive } from '../core/live';
import type { Folder, StudyDocument } from '../core/models';
import { ConfirmDialog, NameDialog } from './dialog';

/** Move, rename, process again and delete. Used by the list and by the detail page. */
@Component({
  selector: 'app-document-actions',
  imports: [ConfirmDialog, LucidePencil, LucideRotateCw, LucideTrash2, NameDialog],
  templateUrl: './document-actions.html',
})
export class DocumentActions {
  readonly document = input.required<StudyDocument>();
  readonly folders = input.required<Folder[]>();
  readonly deleted = output();

  private readonly api = inject(Api);
  protected readonly dialog = signal<'rename' | 'delete' | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly active = computed(() => isActive(this.document()));

  protected readonly rename = (name: string) =>
    this.api.updateDocument(this.document().id, { name });

  protected readonly remove = async () => {
    await this.api.deleteDocument(this.document().id);
    this.deleted.emit();
  };

  protected move(folderId: string) {
    this.attempt(this.api.updateDocument(this.document().id, { folder_id: folderId || null }));
  }

  protected reprocess() {
    this.attempt(this.api.reprocess(this.document().id));
  }

  private async attempt(action: Promise<unknown>) {
    this.error.set(null);
    await action.catch((error: Error) => this.error.set(error.message));
  }
}
