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
  /** null = not searchable */
  index: DocumentIndex | null;
}

export interface DocumentIndex {
  chunk_count: number;
  strategy: ChunkStrategy;
  chunk_size: number;
  chunk_overlap: number;
  embedding_model: string;
  dimensions: number;
}

export interface Chunk {
  position: number;
  page_number: number;
  text: string;
  token_count: number;
  vector_start: number[];
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

/** A passage found for an answer. [S1] in the answer refers to number 1. */
export interface Source {
  number: number;
  document_id: string | null;
  document_name: string;
  unit: StudyDocument['unit'];
  page_number: number;
  text: string;
  score: number;
  used: boolean;
  cited: boolean;
}

export interface AnswerStep {
  stage: string;
  duration_ms: number;
  detail: string;
  query?: string | null;
  vector_start?: number[] | null;
  dimensions?: number | null;
}

export interface LlmCall {
  purpose: 'rewrite' | 'answer';
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number | null;
  first_token_ms: number | null;
  latency_ms: number;
}

export interface Message {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
  status: 'answered' | 'not_found' | 'uncited' | 'stopped' | 'failed' | null;
  provider: string | null;
  model: string | null;
  steps: AnswerStep[];
  sources: Source[];
  calls: LlmCall[];
}

export type Level = 'beginner' | 'intermediate' | 'advanced';

/** One line of the streamed answer. backend/app/services/rag/chat.py describes them. */
export type AnswerEvent =
  | { type: 'step'; step: AnswerStep }
  | { type: 'sources'; sources: Source[] }
  | { type: 'text'; text: string }
  | { type: 'done'; message: Message }
  | { type: 'error'; message: string };

export type ChunkStrategy = 'sentence' | 'fixed';

export interface Chunking {
  strategy: ChunkStrategy;
  chunk_size: number;
  chunk_overlap: number;
}

export interface Retrieval {
  top_k: number;
  min_score: number;
}

export interface SearchSettings {
  chunking: Chunking;
  retrieval: Retrieval;
  embedding_model: string;
  embedding_downloaded: boolean;
  dimensions: number;
  max_tokens: number;
  vectors: number;
  indexed_documents: number;
  outdated_documents: number;
  indexing: number;
}

export interface LlmSettings {
  provider: string;
  model: string;
  problem: string | null;
  demo: boolean;
  providers: {
    id: string;
    label: string;
    ready: boolean;
    problem: string | null;
    /** Empty means that the user types the name of a model. */
    models: { id: string; label: string }[];
  }[];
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
  recent_conversations: Conversation[];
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
