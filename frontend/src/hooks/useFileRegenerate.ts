import { useState } from 'react';
import { regenerateFile } from '@/services/api';

interface UseFileRegenerateResult {
  regenerate: (jobId: string) => Promise<boolean>;
  isRegenerating: boolean;
  error: string | null;
}

export function useFileRegenerate(): UseFileRegenerateResult {
  const [isRegenerating, setIsRegenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const regenerate = async (jobId: string): Promise<boolean> => {
    setIsRegenerating(true);
    setError(null);

    try {
      const result = await regenerateFile(jobId);

      if (result.success) {
        return true;
      } else {
        setError(result.error?.message || 'Failed to regenerate file');
        return false;
      }
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Unknown error occurred';
      setError(errorMessage);
      return false;
    } finally {
      setIsRegenerating(false);
    }
  };

  return {
    regenerate,
    isRegenerating,
    error,
  };
}
