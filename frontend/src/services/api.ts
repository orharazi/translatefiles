import axios, { AxiosError } from 'axios';
import {
  ApiResponse,
  UploadResponse,
  JobStatusResponse,
  TranslationJob,
} from '@/types';
import { API_BASE_URL } from '@/utils/constants';

const api = axios.create({
  baseURL: `${API_BASE_URL}/api/v1`,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Response interceptor for error handling
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiResponse>) => {
    if (error.response?.data) {
      throw new Error(
        error.response.data.error?.message || 'An error occurred'
      );
    }
    if (error.request) {
      throw new Error('No response from server. Please check your connection.');
    }
    throw new Error(error.message || 'An unexpected error occurred');
  }
);

export const uploadFile = async (
  file: File,
  sourceLanguage: string | null,
  targetLanguage: string
): Promise<ApiResponse<UploadResponse>> => {
  try {
    const formData = new FormData();
    formData.append('file', file);
    if (sourceLanguage) {
      formData.append('source_language', sourceLanguage);
    }
    formData.append('target_language', targetLanguage);

    const response = await api.post<ApiResponse<UploadResponse>>(
      '/jobs',
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      }
    );

    return response.data;
  } catch (error) {
    return {
      success: false,
      error: {
        code: 'UPLOAD_ERROR',
        message: error instanceof Error ? error.message : 'Upload failed',
      },
    };
  }
};

export const getJobStatus = async (
  jobId: string
): Promise<ApiResponse<JobStatusResponse>> => {
  try {
    const response = await api.get<ApiResponse<JobStatusResponse>>(
      `/jobs/${jobId}/status`
    );
    return response.data;
  } catch (error) {
    return {
      success: false,
      error: {
        code: 'FETCH_ERROR',
        message: error instanceof Error ? error.message : 'Failed to fetch job status',
      },
    };
  }
};

export const getJob = async (
  jobId: string
): Promise<ApiResponse<any>> => {
  try {
    const response = await api.get(`/jobs/${jobId}`);
    // Backend returns job directly, not wrapped in ApiResponse
    return {
      success: true,
      data: response.data
    };
  } catch (error) {
    return {
      success: false,
      error: {
        code: 'FETCH_ERROR',
        message: error instanceof Error ? error.message : 'Failed to fetch job details',
      },
    };
  }
};

export const downloadFile = async (
  jobId: string,
  fileName: string
): Promise<void> => {
  try {
    const response = await api.get(`/jobs/${jobId}/download`, {
      responseType: 'blob',
    });

    // Create a download link
    const url = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement('a');
    link.href = url;

    // Extract file extension from original filename
    const extension = fileName.split('.').pop();
    // Create translated filename
    const translatedFileName = fileName.replace(
      `.${extension}`,
      `_translated.${extension}`
    );

    link.setAttribute('download', translatedFileName);
    document.body.appendChild(link);
    link.click();

    // Cleanup
    link.parentNode?.removeChild(link);
    window.URL.revokeObjectURL(url);
  } catch (error) {
    throw new Error(
      error instanceof Error ? error.message : 'Download failed'
    );
  }
};

export const cancelJob = async (jobId: string): Promise<ApiResponse> => {
  try {
    const response = await api.post<ApiResponse>(`/jobs/${jobId}/cancel`);
    return response.data;
  } catch (error) {
    return {
      success: false,
      error: {
        code: 'CANCEL_ERROR',
        message: error instanceof Error ? error.message : 'Failed to cancel job',
      },
    };
  }
};

export const deleteJob = async (jobId: string): Promise<ApiResponse> => {
  try {
    const response = await api.delete<ApiResponse>(`/jobs/${jobId}`);
    return response.data;
  } catch (error) {
    return {
      success: false,
      error: {
        code: 'DELETE_ERROR',
        message: error instanceof Error ? error.message : 'Failed to delete job',
      },
    };
  }
};

export const mapJobStatusToTranslationJob = (
  jobStatus: any
): TranslationJob => {
  // Backend returns snake_case fields, frontend uses camelCase
  return {
    id: jobStatus.id,
    fileName: jobStatus.file_name,
    sourceLanguage: jobStatus.source_language,
    targetLanguage: jobStatus.target_language,
    status: jobStatus.status,  // This is the key field!
    progress: jobStatus.progress || 0,
    error: jobStatus.error_message,
    createdAt: jobStatus.created_at,
    completedAt: jobStatus.completed_at,
  };
};

// Update segment language and re-translate
export const updateSegmentLanguage = async (
  jobId: string,
  segmentId: string,
  detectedLanguage: string
): Promise<ApiResponse<any>> => {
  try {
    const response = await api.patch(
      `/jobs/${jobId}/segments/${segmentId}`,
      { detected_language: detectedLanguage, force_retranslate: true }
    );
    return {
      success: true,
      data: response.data,
    };
  } catch (error) {
    return {
      success: false,
      error: {
        code: 'UPDATE_SEGMENT_ERROR',
        message: error instanceof Error ? error.message : 'Failed to update segment',
      },
    };
  }
};

// Re-translate a single segment with current detected language
export const retranslateSegment = async (
  jobId: string,
  segmentId: string,
  detectedLanguage: string
): Promise<ApiResponse<any>> => {
  try {
    // Use PATCH endpoint with current detected language to force re-translation
    const response = await api.patch(
      `/jobs/${jobId}/segments/${segmentId}`,
      { detected_language: detectedLanguage, force_retranslate: true }
    );
    return {
      success: true,
      data: response.data,
    };
  } catch (error) {
    return {
      success: false,
      error: {
        code: 'RETRANSLATE_ERROR',
        message: error instanceof Error ? error.message : 'Failed to re-translate segment',
      },
    };
  }
};

// Regenerate file with modified segments
export const regenerateFile = async (
  jobId: string
): Promise<ApiResponse<any>> => {
  try {
    const response = await api.post(`/jobs/${jobId}/regenerate`);
    return {
      success: true,
      data: response.data,
    };
  } catch (error) {
    return {
      success: false,
      error: {
        code: 'REGENERATE_ERROR',
        message: error instanceof Error ? error.message : 'Failed to regenerate file',
      },
    };
  }
};

// Download specific version
export const downloadFileVersion = async (
  jobId: string,
  fileName: string,
  version?: number
): Promise<void> => {
  try {
    const url = version
      ? `/jobs/${jobId}/download?version=${version}`
      : `/jobs/${jobId}/download`;

    const response = await api.get(url, {
      responseType: 'blob',
    });

    // Create a download link
    const blobUrl = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement('a');
    link.href = blobUrl;

    // Extract file extension from original filename
    const extension = fileName.split('.').pop();
    // Create translated filename with version
    const versionSuffix = version ? `_v${version}` : '';
    const translatedFileName = fileName.replace(
      `.${extension}`,
      `_translated${versionSuffix}.${extension}`
    );

    link.setAttribute('download', translatedFileName);
    document.body.appendChild(link);
    link.click();

    // Cleanup
    link.parentNode?.removeChild(link);
    window.URL.revokeObjectURL(blobUrl);
  } catch (error) {
    throw new Error(
      error instanceof Error ? error.message : 'Download failed'
    );
  }
};

export default api;
