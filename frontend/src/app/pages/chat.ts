import {
  afterRenderEffect,
  Component,
  computed,
  effect,
  type ElementRef,
  inject,
  input,
  linkedSignal,
  signal,
  viewChild,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { LucidePencil, LucidePlus, LucideSend, LucideSquare, LucideTrash2 } from '@lucide/angular';
import { Api } from '../core/api';
import { live } from '../core/live';
import type {
  AnswerEvent,
  Conversation,
  Folder,
  Level,
  LlmSettings,
  Message,
  StudyDocument,
} from '../core/models';
import { Answer } from '../shared/answer';
import { ConfirmDialog, NameDialog } from '../shared/dialog';
import { LoadState } from '../shared/load-state';
import { Notice } from '../shared/notice';

/** The question being answered now. It is replaced by the saved messages when it is done. */
interface Pending {
  conversationId: string;
  /** How many messages were saved before this question. */
  before: number;
  question: string;
  answer: Message;
  running: boolean;
  error: string | null;
}

const EXAMPLES = [
  'What is the difference between supervised and unsupervised learning?',
  'Explain Chapter 1 from zero',
  'Which page discusses gradient descent?',
];

@Component({
  selector: 'app-chat',
  imports: [
    Answer,
    ConfirmDialog,
    LoadState,
    LucidePencil,
    LucidePlus,
    LucideSend,
    LucideSquare,
    LucideTrash2,
    NameDialog,
    Notice,
    RouterLink,
  ],
  templateUrl: './chat.html',
})
export class Chat {
  /** From the address: ?c=<conversation id> and ?doc=<document id>. */
  readonly c = input<string>();
  readonly doc = input<string>();

  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly end = viewChild<ElementRef<HTMLElement>>('end');
  private abort?: AbortController;

  protected readonly examples = EXAMPLES;
  protected readonly levels: { key: Level; label: string }[] = [
    { key: 'beginner', label: 'Beginner' },
    { key: 'intermediate', label: 'Intermediate' },
    { key: 'advanced', label: 'Advanced' },
  ];
  protected readonly level = signal<Level>('beginner');
  protected readonly draft = signal('');
  protected readonly sendError = signal<string | null>(null);
  protected readonly dialog = signal<'rename' | 'delete' | null>(null);
  protected readonly pending = signal<Pending | null>(null);

  protected readonly conversations = live<Conversation[]>(() => '/api/conversations');
  protected readonly conversation = live<Conversation & { messages: Message[] }>(() =>
    this.c() ? `/api/conversations/${this.c()}` : undefined,
  );
  protected readonly llm = live<LlmSettings>(() => '/api/settings/llm');
  protected readonly folders = live<Folder[]>(() => '/api/folders');
  private readonly allDocuments = live<StudyDocument[]>(
    () => '/api/documents',
    (list) => list.some((d) => d.status === 'queued' || d.status === 'processing'),
  );
  protected readonly documents = computed(() =>
    this.allDocuments.data()?.filter((d) => d.status === 'ready' && d.index),
  );

  /** 'all', 'doc:<id>' or 'folder:<id>' */
  protected readonly scope = linkedSignal(() => (this.doc() ? `doc:${this.doc()}` : 'all'));
  private readonly scopeIds = computed(() => {
    const [kind, id] = this.scope().split(':');
    if (kind === 'doc') return [id];
    if (kind !== 'folder') return null;
    return (this.documents() ?? []).filter((d) => d.folder_id === id).map((d) => d.id);
  });

  private readonly saved = computed(() => {
    const data = this.conversation.data(); // may still be the previous conversation
    return data && data.id === this.c() ? data : undefined;
  });
  protected readonly title = computed(() => this.saved()?.title);
  /** Only the running answer of the conversation on screen. */
  protected readonly current = computed(() => {
    const pending = this.pending();
    return pending?.conversationId === this.c() ? pending : null;
  });
  protected readonly messages = computed(() => {
    const messages = this.saved()?.messages ?? [];
    const current = this.current();
    return current ? messages.slice(0, current.before) : messages;
  });
  protected readonly busy = computed(() => this.pending()?.running ?? false);
  protected readonly loading = computed(() => !!this.c() && !this.saved() && !this.current());

  constructor() {
    // The finished answer has arrived from the database, so the temporary one can go.
    effect(() => {
      const current = this.current();
      if (!current || current.running) return;
      if ((this.saved()?.messages.length ?? 0) >= current.before + 2) this.pending.set(null);
    });
    // Follow the conversation: a new question, a growing answer, another conversation.
    afterRenderEffect(() => {
      this.messages();
      const answer = this.current()?.answer;
      if (answer && !answer.content && answer.steps.length) return;
      this.end()?.nativeElement.scrollIntoView({ block: 'end' });
    });
  }

  protected onKey(event: KeyboardEvent) {
    // isComposing: Enter also confirms a word in Japanese or Chinese keyboards.
    if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    this.send(this.draft());
  }

  protected async send(text: string) {
    const question = text.trim();
    if (!question || this.busy() || !this.documents()?.length) return;
    const document_ids = this.scopeIds();
    if (document_ids?.length === 0) {
      this.sendError.set('This folder has no searchable documents.');
      return;
    }
    this.sendError.set(null);
    this.abort = new AbortController();
    const before = this.saved()?.messages.length ?? 0;
    this.pending.set({
      conversationId: this.c() ?? '',
      before,
      question,
      answer: emptyAnswer(),
      running: true,
      error: null,
    });
    this.draft.set('');

    try {
      let id = this.c();
      if (!id) {
        id = (await this.api.createConversation(question.slice(0, 200))).id;
        this.update({ conversationId: id });
        this.router.navigate([], {
          queryParams: { c: id },
          queryParamsHandling: 'merge',
          replaceUrl: true,
        });
      }
      const body = { question, level: this.level(), document_ids };
      await this.api.ask(id, body, (event) => this.receive(event), this.abort.signal);
    } catch (error) {
      // Refused before it was saved, so give the question back.
      this.pending.set(null);
      this.draft.set(question);
      this.sendError.set((error as Error).message);
      return;
    }
    this.update({ running: false });
  }

  protected stop() {
    this.abort?.abort();
    this.update({ answer: { ...this.pending()!.answer, status: 'stopped' } });
    // The backend notices the closed connection a moment later and saves what it has.
    setTimeout(() => this.conversation.reload(), 500);
  }

  private receive(event: AnswerEvent) {
    const answer = this.pending()!.answer;
    switch (event.type) {
      case 'step':
        return this.update({ answer: { ...answer, steps: [...answer.steps, event.step] } });
      case 'sources':
        return this.update({ answer: { ...answer, sources: event.sources } });
      case 'text':
        return this.update({ answer: { ...answer, content: answer.content + event.text } });
      case 'done':
        return this.update({ answer: event.message });
      case 'error':
        return this.update({ error: event.message });
    }
  }

  private update(changes: Partial<Pending>) {
    this.pending.update((pending) => pending && { ...pending, ...changes });
  }

  protected readonly rename = (title: string) => this.api.renameConversation(this.c()!, title);
  protected readonly remove = async () => {
    await this.api.deleteConversation(this.c()!);
    this.router.navigate(['/chat']);
  };
}

const emptyAnswer = (): Message => ({
  id: 0,
  role: 'assistant',
  content: '',
  created_at: new Date().toISOString(),
  status: null,
  provider: null,
  model: null,
  steps: [],
  sources: [],
  calls: [],
});
