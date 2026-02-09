export type JobStatus = 'pending' | 'processing' | 'completed' | 'failed';

export interface Language {
  code: string;
  name: string;
  flag: string;
}

export interface TranslationJob {
  id: string;
  fileName: string;
  sourceLanguage: string | null;
  targetLanguage: string;
  status: JobStatus;
  progress: number;
  estimatedTime?: number;
  error?: string;
  createdAt?: string;
  completedAt?: string;
}

export interface ApiResponse<T = unknown> {
  success: boolean;
  data?: T;
  message?: string;
  error?: {
    code: string;
    message: string;
    details?: string;
  };
}

export interface UploadResponse {
  job_id: string;
  status: JobStatus;
  estimated_time?: number;
}

export interface JobStatusResponse {
  job_id: string;
  file_name: string;
  source_language: string | null;
  target_language: string;
  status: JobStatus;
  progress: number;
  error?: string;
  created_at?: string;
  completed_at?: string;
}

export interface ProgressUpdate {
  job_id: string;
  progress: number;
  stage?: string;
  status: JobStatus;
  error?: string;
}

export interface FileValidation {
  isValid: boolean;
  error?: string;
}

export interface TranslationChunk {
  job_id: string;
  chunk_index: number;
  total_chunks: number;
  original_text: string;
  translated_text: string;
  progress: number;
  stage: string;
  timestamp: string;
}

export interface SegmentTranslation {
  job_id: string;
  segment_id: string;
  segment_index: number;
  total_segments: number;
  original_text: string;
  translated_text: string;
  detected_language: string;
  progress: number;
  stage: string;
  timestamp: string;
}

export interface TranslationSegment {
  segment_id: string;
  original_text: string;
  translated_text: string;
  detected_language: string | null;
  language_confidence: number;
  status: string;
  target_language?: string;
  is_modified?: boolean;
}

export interface TranslationData {
  job_id: string;
  source_language: string | null;
  target_language: string;
  original_text: string;
  translated_text: string;
  file_name: string;
  completed_at: string;
  segments?: TranslationSegment[];
}

export interface FileVersion {
  version_number: number;
  file_path: string;
  created_at: string;
  modified_segments_count: number;
  is_original: boolean;
}

export interface JobWithVersions {
  id: string;
  file_name: string;
  source_language: string | null;
  target_language: string;
  status: JobStatus;
  progress: number;
  error_message?: string;
  created_at: string;
  completed_at?: string;
  versions?: FileVersion[];
  current_version?: number;
  modified_segments_count?: number;
}

export interface UpdateSegmentRequest {
  target_language: string;
}

export interface UpdateSegmentResponse {
  segment_id: string;
  translated_text: string;
  target_language: string;
  status: string;
}

export interface RegenerateFileResponse {
  job_id: string;
  version_number: number;
  status: string;
  message: string;
}
