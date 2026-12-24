import { DecimalPipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  LucideBookOpenCheck,
  LucideChartNoAxesCombined,
  LucideDynamicIcon,
  LucideFiles,
  LucideFileStack,
  LucideListChecks,
  LucideMessageCircleQuestionMark,
  LucideMessagesSquare,
  LucideScrollText,
  LucideSigma,
  LucideUpload,
} from '@lucide/angular';
import { Api } from '../core/api';
import { PluralPipe, TimeAgoPipe } from '../core/format';
import { live } from '../core/live';
import type { Dashboard as DashboardData } from '../core/models';
import { FileType } from '../shared/file-type';
import { LoadState } from '../shared/load-state';
import { Notice } from '../shared/notice';
import { PagesChart } from '../shared/pages-chart';
import { Pipeline } from '../shared/pipeline';
import { StatusBadge } from '../shared/status-badge';
import { UploadDialog } from '../shared/upload-dialog';

@Component({
  selector: 'app-dashboard',
  imports: [
    DecimalPipe,
    FileType,
    LoadState,
    LucideDynamicIcon,
    LucideUpload,
    Notice,
    PagesChart,
    Pipeline,
    RouterLink,
    StatusBadge,
    TimeAgoPipe,
    UploadDialog,
  ],
  templateUrl: './dashboard.html',
})
export class Dashboard {
  private readonly api = inject(Api);
  protected readonly dashboard = live<DashboardData>(
    () => '/api/dashboard',
    (d) => d.processing > 0,
  );
  protected readonly uploading = signal(false);
  protected readonly loadingSamples = signal(false);
  protected readonly samplesError = signal<string | null>(null);

  protected readonly stats = computed(() => {
    const d = this.dashboard.data();
    if (!d) return [];
    const state = [
      d.processing && `${d.processing} in progress`,
      d.failed && `${d.failed} failed`,
    ].filter(Boolean);
    const documents = state.join(', ') || (d.documents ? 'all processed' : 'none yet');
    const words = new PluralPipe().transform(d.words, 'word');
    return [
      { label: 'Documents', icon: LucideFileStack, value: d.documents, note: documents },
      { label: 'Pages processed', icon: LucideFiles, value: d.pages, note: words },
      {
        label: 'Questions asked',
        icon: LucideMessageCircleQuestionMark,
        value: d.questions_asked,
        phase: 2,
      },
      { label: 'Quizzes generated', icon: LucideListChecks, value: d.quizzes_generated, phase: 3 },
      {
        label: 'Learning progress',
        icon: LucideBookOpenCheck,
        value: d.learning_progress,
        phase: 5,
      },
    ];
  });

  protected readonly typeBars = computed(() => {
    const types = this.dashboard.data()?.documents_by_type ?? [];
    const most = Math.max(...types.map((t) => t.documents));
    return types.map((t) => ({ ...t, percent: (t.documents / most) * 100 }));
  });

  protected readonly actions = [
    { label: 'Ask AI', icon: LucideMessagesSquare, path: '/chat', phase: 2 },
    { label: 'Generate quiz', icon: LucideListChecks, path: '/quiz', phase: 3 },
    { label: 'Summarize document', icon: LucideScrollText, path: '/summarizer', phase: 3 },
    { label: 'Explain mathematics', icon: LucideSigma, path: '/mathematics', phase: 3 },
    { label: 'View progress', icon: LucideChartNoAxesCombined, path: '/analytics', phase: 5 },
  ];

  protected async loadSamples() {
    this.loadingSamples.set(true);
    this.samplesError.set(null);
    await this.api.loadSamples().catch((error: Error) => this.samplesError.set(error.message));
    this.loadingSamples.set(false);
  }
}
