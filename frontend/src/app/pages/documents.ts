import { Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  LucideFolderPlus,
  LucidePencil,
  LucideSearch,
  LucideTrash2,
  LucideUpload,
} from '@lucide/angular';
import { Api } from '../core/api';
import { FileSizePipe, PluralPipe, TimeAgoPipe } from '../core/format';
import { isActive, live } from '../core/live';
import type { Folder, StudyDocument } from '../core/models';
import { ConfirmDialog, NameDialog } from '../shared/dialog';
import { DocumentActions } from '../shared/document-actions';
import { FileType } from '../shared/file-type';
import { LoadState } from '../shared/load-state';
import { Notice } from '../shared/notice';
import { StatusBadge } from '../shared/status-badge';
import { UploadDialog } from '../shared/upload-dialog';

@Component({
  selector: 'app-documents',
  imports: [
    ConfirmDialog,
    DocumentActions,
    FileSizePipe,
    FileType,
    LoadState,
    LucideFolderPlus,
    LucidePencil,
    LucideSearch,
    LucideTrash2,
    LucideUpload,
    NameDialog,
    Notice,
    PluralPipe,
    RouterLink,
    StatusBadge,
    TimeAgoPipe,
    UploadDialog,
  ],
  templateUrl: './documents.html',
})
export class Documents {
  private readonly api = inject(Api);

  /** '' = all documents, 'none' = unfiled, anything else = a folder id. */
  protected readonly folder = signal('');
  protected readonly search = signal('');
  protected readonly dialog = signal<'upload' | 'new' | 'rename' | 'delete' | null>(null);
  protected readonly loadingSamples = signal(false);
  protected readonly samplesNote = signal<{ tone: 'info' | 'bad'; text: string } | null>(null);

  protected readonly folders = live<Folder[]>(() => '/api/folders');
  protected readonly documents = live<StudyDocument[]>(
    () => {
      const query = new URLSearchParams();
      if (this.folder()) query.set('folder_id', this.folder());
      if (this.search().trim()) query.set('search', this.search().trim());
      return `/api/documents?${query}`;
    },
    (documents) => documents.some(isActive),
  );
  protected readonly selected = computed(() =>
    this.folders.data()?.find((f) => f.id === this.folder()),
  );
  protected readonly uploadFolder = computed(() => this.selected()?.id ?? null);

  protected readonly createFolder = (name: string) => this.api.createFolder(name);
  protected readonly renameFolder = (name: string) => this.api.renameFolder(this.folder(), name);
  protected readonly deleteFolder = async () => {
    await this.api.deleteFolder(this.folder());
    this.folder.set('');
  };

  protected async loadSamples() {
    this.loadingSamples.set(true);
    this.samplesNote.set(null);
    try {
      const added = await this.api.loadSamples();
      if (!added.length) {
        this.samplesNote.set({ tone: 'info', text: 'The samples are already loaded.' });
      }
    } catch (error) {
      this.samplesNote.set({ tone: 'bad', text: (error as Error).message });
    }
    this.loadingSamples.set(false);
  }
}
