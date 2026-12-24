import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable, signal } from '@angular/core';
import { firstValueFrom, type Observable } from 'rxjs';
import type { Folder, StudyDocument, UploadResult } from './models';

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
