import { useState } from 'react';
import { uploadFile as uploadFileApi } from '@/services/api';
import { ApiResponse, UploadResponse } from '@/types';

export const useFileUpload = () => {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const uploadFile = async (
    file: File,
    sourceLanguage: string | null,
    targetLanguage: string
  ): Promise<ApiResponse<UploadResponse>> => {
    setIsLoading(true);
    setError(null);

    try {
      const result = await uploadFileApi(file, sourceLanguage, targetLanguage);

      if (!result.success) {
        setError(result.error?.message || 'Upload failed');
      }

      return result;
    } catch (err) {
      const errorMessage =
        err instanceof Error ? err.message : 'An unexpected error occurred';
      setError(errorMessage);
      return {
        success: false,
        error: {
          code: 'UPLOAD_ERROR',
          message: errorMessage,
        },
      };
    } finally {
      setIsLoading(false);
    }
  };

  return {
    uploadFile,
    isLoading,
    error,
  };
};
