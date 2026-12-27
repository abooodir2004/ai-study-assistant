import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable, signal } from '@angular/core';
import { firstValueFrom, type Observable } from 'rxjs';
import type {
  AnswerEvent,
  Chunking,
  Conversation,
  Folder,
  Level,
  LlmSettings,
  Retrieval,
  SearchSettings,
  StudyDocument,
  UploadResult,
} from './models';

/**
 * Every write to the backend goes through this service.
 * Reads use live() in live.ts, which refreshes when `version` changes.
 */
@Injectable({ providedIn: 'root' })
export class Api {
  private readonly http = inject(HttpClient);
  private readonly writes = signal(0);

  /** Goes up after each write, so that open pages know their data may be old. */
  readonly version = this.writes.asReadonly();

  loadSamples = () => this.send(this.http.post<StudyDocument[]>('/api/samples', null));

  upload(file: File, folderId: string | null) {
    const form = new FormData();
    form.append('files', file);
    if (folderId) form.append('folder_id', folderId);
    return this.send(this.http.post<UploadResult>('/api/documents', form));
  }

  updateDocument(id: string, changes: { name?: string; folder_id?: string | null }) {
    return this.send(this.http.patch<StudyDocument>(`/api/documents/${id}`, changes));
  }

  reprocess = (id: string) =>
    this.send(this.http.post<StudyDocument>(`/api/documents/${id}/reprocess`, null));

  deleteDocument = (id: string) => this.send(this.http.delete<void>(`/api/documents/${id}`));

  createFolder = (name: string) => this.send(this.http.post<Folder>('/api/folders', { name }));

  renameFolder = (id: string, name: string) =>
    this.send(this.http.patch<Folder>(`/api/folders/${id}`, { name }));

  deleteFolder = (id: string) => this.send(this.http.delete<void>(`/api/folders/${id}`));

  createConversation = (title: string) =>
    this.send(this.http.post<Conversation>('/api/conversations', { title }));

  renameConversation = (id: string, title: string) =>
    this.send(this.http.patch<Conversation>(`/api/conversations/${id}`, { title }));

  deleteConversation = (id: string) =>
    this.send(this.http.delete<void>(`/api/conversations/${id}`));

  setChunking = (body: Chunking) =>
    this.send(this.http.put<SearchSettings>('/api/settings/search/chunking', body));

  setRetrieval = (body: Retrieval) =>
    this.send(this.http.put<SearchSettings>('/api/settings/search/retrieval', body));

  reindex = () =>
    this.send(this.http.post<{ documents: number }>('/api/settings/search/reindex', null));

  setLlm = (provider: string, model: string) =>
    this.send(this.http.put<LlmSettings>('/api/settings/llm', { provider, model }));

  checkLlm = () => this.send(this.http.post<void>('/api/settings/llm/check', null));

  /**
   * Asks a question and calls `onEvent` for each line of the answer while it is written.
   * HttpClient waits for the end of a response, so this uses the browser's fetch().
   */
  async ask(
    conversationId: string,
    body: { question: string; level: Level; document_ids: string[] | null },
    onEvent: (event: AnswerEvent) => void,
    signal: AbortSignal,
  ): Promise<void> {
    try {
      const response = await fetch(`/api/conversations/${conversationId}/messages`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        signal,
      }).catch((error) => {
        if (signal.aborted) throw error;
        throw new HttpErrorResponse({ status: 0 });
      });
      if (!response.ok) {
        const error = await response.json().catch(() => null);
        throw new HttpErrorResponse({ status: response.status, error });
      }
      await readLines(response, (line) => onEvent(JSON.parse(line)));
    } catch (error) {
      if (!signal.aborted) throw new Error(errorMessage(error));
    } finally {
      this.writes.update((n) => n + 1);
    }
  }

  /** Runs a request as a Promise. Failures become an Error with a readable message. */
  private async send<T>(request: Observable<T>): Promise<T> {
    try {
      return await firstValueFrom(request);
    } catch (error) {
      throw new Error(errorMessage(error));
    } finally {
      this.writes.update((n) => n + 1);
    }
  }
}

/** A network packet can end in the middle of a line, so keep the rest for the next one. */
export async function readLines(response: Response, onLine: (line: string) => void) {
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let rest = '';
  for (;;) {
    const { done, value } = await reader.read();
    const lines = (rest + (value ?? '')).split('\n');
    rest = done ? '' : lines.pop()!;
    lines.filter((line) => line.trim()).forEach(onLine);
    if (done) return;
  }
}

/** FastAPI sends a string for our own errors and a list for validation errors. */
export function errorMessage(error: unknown): string {
  if (!(error instanceof HttpErrorResponse)) return 'Something went wrong in the app.';
  const detail: unknown = error.error?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((d: { msg: string }) => d.msg).join('. ');
  if (error.status === 0 || error.status >= 500) {
    return 'The backend is not responding. Is it running on port 8000?';
  }
  return `The request failed (${error.status}).`;
}
