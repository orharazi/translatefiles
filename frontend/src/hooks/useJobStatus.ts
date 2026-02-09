import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { getJob, mapJobStatusToTranslationJob } from '@/services/api';
import { TranslationJob } from '@/types';

export const useJobStatus = (jobId: string) => {
  const [job, setJob] = useState<TranslationJob | null>(null);

  const {
    data: response,
    isLoading,
    error: queryError,
    refetch,
  } = useQuery({
    queryKey: ['job', jobId],
    queryFn: async () => {
      console.log('🔍 Fetching job status for:', jobId);
      const result = await getJob(jobId);
      console.log('📥 API Response:', result);
      return result;
    },
    enabled: !!jobId,
    refetchInterval: (query) => {
      const status = query.state.data?.data?.status;
      console.log('⏱️ Polling - current status:', status);

      // Stop polling if job is completed or failed
      if (status === 'completed' || status === 'failed') {
        console.log('✋ Stopping polling, job finished');
        return false;
      }
      // Poll every 2 seconds while processing (faster updates!)
      return 2000;
    },
    retry: 3,
  });

  useEffect(() => {
    if (response?.success && response.data) {
      const mappedJob = mapJobStatusToTranslationJob(response.data);
      console.log('🔄 Job data updated:', {
        status: mappedJob.status,
        progress: mappedJob.progress,
        fileName: mappedJob.fileName
      });
      setJob(mappedJob);
    }
  }, [response]);

  const error = queryError
    ? queryError instanceof Error
      ? queryError.message
      : 'Failed to fetch job status'
    : response?.error?.message || null;

  return {
    job,
    isLoading,
    error,
    refetch,
  };
};
