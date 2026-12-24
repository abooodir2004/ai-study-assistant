/** The shapes the backend sends. They mirror backend/app/schemas/api.py. */
export type DocumentStatus = 'queued' | 'processing' | 'ready' | 'failed';
export type StepStatus = 'pending' | 'running' | 'done' | 'failed';

export interface Step {
  stage: string;
  status: StepStatus;
  duration_ms: number | null;
  detail: string | null;
}

export interface StudyDocument {
  id: string;
  folder_id: string | null;
  name: string;
  original_filename: string;
  file_type: string;
  size_bytes: number;
  is_sample: boolean;
  status: DocumentStatus;
  error_message: string | null;
  warnings: string[];
  unit: 'page' | 'slide' | 'section';
  page_count: number;
  word_count: number;
  ocr_page_count: number;
  file_metadata: Record<string, string>;
  created_at: string;
  processed_at: string | null;
  steps: Step[];
}

export interface PageText {
  number: number;
  title: string | null;
  raw_text: string;
  clean_text: string;
  used_ocr: boolean;
}

export interface Folder {
  id: string;
  name: string;
  document_count: number;
}

export interface UploadResult {
  accepted: StudyDocument[];
  rejected: { filename: string; reason: string }[];
}

export interface Dashboard {
  documents: number;
  pages: number;
  words: number;
  processing: number;
  failed: number;
  /** null means the feature is not built yet, which is different from zero. */
  questions_asked: number | null;
  quizzes_generated: number | null;
  learning_progress: number | null;
  pages_by_day: { day: string; pages: number }[];
  documents_by_type: { file_type: string; documents: number }[];
  recent_documents: StudyDocument[];
  recent_activity: { id: number; kind: string; description: string; created_at: string }[];
}

export interface SystemInfo {
  phase: number;
  database: string;
  max_upload_mb: number;
  max_files_per_upload: number;
  max_pages_per_document: number;
  supported_types: string[];
  ocr_available: boolean;
  ocr_detail: string;
}
