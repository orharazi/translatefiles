import { useState } from 'react';
import { updateSegmentLanguage, retranslateSegment } from '@/services/api';

interface UseSegmentUpdateResult {
  updateLanguage: (jobId: string, segmentId: string, detectedLanguage: string) => Promise<any>;
  retranslate: (jobId: string, segmentId: string, detectedLanguage: string) => Promise<any>;
  isUpdating: boolean;
  error: string | null;
}

export function useSegmentUpdate(): UseSegmentUpdateResult {
  const [isUpdating, setIsUpdating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const updateLanguage = async (
    jobId: string,
    segmentId: string,
    detectedLanguage: string
  ): Promise<any> => {
    setIsUpdating(true);
    setError(null);

    try {
      const result = await updateSegmentLanguage(jobId, segmentId, detectedLanguage);

      if (result.success) {
        return result.data;
      } else {
        setError(result.error?.message || 'Failed to update segment language');
        return null;
      }
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Unknown error occurred';
      setError(errorMessage);
      return null;
    } finally {
      setIsUpdating(false);
    }
  };

  const retranslate = async (
    jobId: string,
    segmentId: string,
    detectedLanguage: string
  ): Promise<any> => {
    setIsUpdating(true);
    setError(null);

    try {
      const result = await retranslateSegment(jobId, segmentId, detectedLanguage);

      if (result.success) {
        return result.data;
      } else {
        setError(result.error?.message || 'Failed to re-translate segment');
        return null;
      }
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Unknown error occurred';
      setError(errorMessage);
      return null;
    } finally {
      setIsUpdating(false);
    }
  };

  return {
    updateLanguage,
    retranslate,
    isUpdating,
    error,
  };
}
