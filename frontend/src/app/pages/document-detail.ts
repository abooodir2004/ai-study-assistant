import { Component, computed, inject, input } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { LucideArrowLeft } from '@lucide/angular';
import { FileSizePipe, PluralPipe, TimeAgoPipe } from '../core/format';
import { isActive, live } from '../core/live';
import type { Folder, StudyDocument } from '../core/models';
import { DocumentActions } from '../shared/document-actions';
import { LoadState } from '../shared/load-state';
import { Notice } from '../shared/notice';
import { Pipeline } from '../shared/pipeline';
import { StatusBadge } from '../shared/status-badge';
import { TextPreview } from '../shared/text-preview';

@Component({
  selector: 'app-document-detail',
  imports: [
    DocumentActions,
    LoadState,
    LucideArrowLeft,
    Notice,
    Pipeline,
    RouterLink,
    StatusBadge,
    TextPreview,
  ],
  templateUrl: './document-detail.html',
})
export class DocumentDetail {
  /** Comes from the address: /documents/:id */
  readonly id = input.required<string>();

  private readonly router = inject(Router);
  protected readonly folders = live<Folder[]>(() => '/api/folders');
  protected readonly document = live<StudyDocument>(() => `/api/documents/${this.id()}`, isActive);

  protected readonly facts = computed(() => {
    const d = this.document.data();
    if (!d) return [];
    const plural = new PluralPipe();
    const facts = [
      { label: 'File', value: d.original_filename },
      { label: 'Size', value: new FileSizePipe().transform(d.size_bytes) },
      { label: 'Uploaded', value: new TimeAgoPipe().transform(d.created_at) },
    ];
    if (d.status === 'ready') {
      facts.push({ label: 'Length', value: plural.transform(d.page_count, d.unit) });
      facts.push({ label: 'Words', value: d.word_count.toLocaleString('en') });
      if (d.ocr_page_count) {
        facts.push({ label: 'Read with OCR', value: plural.transform(d.ocr_page_count, 'page') });
      }
    }
    if (d.file_metadata['author'])
      facts.push({ label: 'Author', value: d.file_metadata['author'] });
    return facts;
  });

  protected leave() {
    this.router.navigateByUrl('/documents', { replaceUrl: true });
  }
}
