import { httpResource } from '@angular/common/http';
import { computed, effect, inject, linkedSignal, type Signal, untracked } from '@angular/core';
import { Api, errorMessage } from './api';
import type { StudyDocument } from './models';

const POLL_MS = 800;

export interface Live<T> {
  /** The newest value. The previous one stays visible while the next is loading. */
  data: Signal<T | undefined>;
  error: Signal<string | null>;
  loading: Signal<boolean>;
  reload: () => void;
}

/**
 * Reads a URL and keeps it up to date: it loads again when the URL changes, after every write,
 * and every 0.8 seconds while `busy` says that the backend is still working.
 */
export function live<T>(url: () => string | undefined, busy = (_value: T) => false): Live<T> {
  const api = inject(Api);
  const resource = httpResource<T>(url);

  const data = linkedSignal<T | undefined, T | undefined>({
    source: () => (resource.hasValue() ? resource.value() : undefined),
    computation: (value, previous) => value ?? previous?.value,
  });

  effect(() => {
    api.version();
    untracked(() => resource.reload());
  });

  effect((onCleanup) => {
    if (resource.isLoading() || !resource.hasValue() || !busy(resource.value() as T)) return;
    const timer = setTimeout(() => resource.reload(), POLL_MS);
    onCleanup(() => clearTimeout(timer));
  });

  return {
    data: data.asReadonly(),
    error: computed(() => {
      const error = resource.error();
      return error ? errorMessage(error) : null;
    }),
    loading: resource.isLoading,
    reload: () => resource.reload(),
  };
}

export const isActive = (d: StudyDocument) => d.status === 'queued' || d.status === 'processing';
