'use client';

import { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { useJobStatus } from '@/hooks/useJobStatus';
import { useProgress } from '@/hooks/useProgress';
import ProgressTracker from '@/components/ProgressTracker';
import DownloadButton from '@/components/DownloadButton';
import LiveTranslationViewer from '@/components/LiveTranslationViewer';
import TranslationReviewModal from '@/components/TranslationReviewModal';
import VersionSelector from '@/components/VersionSelector';
import { cancelJob, getJob } from '@/services/api';
import { JobWithVersions } from '@/types';

interface Step {
  id: string;
  label: string;
  description: string;
}

const TRANSLATION_STEPS: Step[] = [
  {
    id: 'pending',
    label: 'Queued',
    description: 'Your file is in the queue',
  },
  {
    id: 'parsing',
    label: 'Parsing',
    description: 'Extracting content from file',
  },
  {
    id: 'translating',
    label: 'Translating',
    description: 'Translating text with AI',
  },
  {
    id: 'reconstructing',
    label: 'Reconstructing',
    description: 'Building translated file',
  },
  {
    id: 'completed',
    label: 'Completed',
    description: 'Translation finished',
  },
];

export default function TranslatePage() {
  const params = useParams();
  const router = useRouter();
  const jobId = params.jobId as string;
  const { job, isLoading, error, refetch } = useJobStatus(jobId);
  const { stage: wsStage, progress: wsProgress, status: wsStatus, isConnected, hasReceivedUpdate } = useProgress(jobId);
  const [showReviewModal, setShowReviewModal] = useState(false);
  const [isCancelling, setIsCancelling] = useState(false);
  const [jobWithVersions, setJobWithVersions] = useState<JobWithVersions | null>(null);
  const [isLoadingVersions, setIsLoadingVersions] = useState(false);

  // Fetch job with versions when job is completed
  useEffect(() => {
    const fetchJobVersions = async () => {
      if (job?.status === 'completed' && !isLoadingVersions) {
        setIsLoadingVersions(true);
        try {
          const result = await getJob(jobId);
          if (result.success && result.data) {
            setJobWithVersions(result.data);
          }
        } catch (err) {
          console.error('Failed to fetch job versions:', err);
        } finally {
          setIsLoadingVersions(false);
        }
      }
    };

    fetchJobVersions();
  }, [job?.status, jobId]);

  // Smart status priority logic:
  // 1. ALWAYS trust polling for final states (completed/failed) - most reliable
  // 2. Use WebSocket for real-time updates during processing (if it has received updates)
  // 3. Fall back to polling if WebSocket is stale (hasn't received updates yet)
  // 4. Show "processing" if WebSocket is connecting but hasn't received data yet (better UX than "pending")
  const currentStatus: string =
    (job?.status === 'completed' || job?.status === 'failed')
      ? job.status  // ✅ Always use polling for final states
      : hasReceivedUpdate
        ? (wsStatus || 'processing')  // ✅ Use WebSocket if it has received updates
        : (job?.status || (isConnected ? 'processing' : 'pending'));  // ✅ Show "processing" if connected but waiting for data

  // Progress priority: Prefer WebSocket if it has updates AND is greater than polling,
  // otherwise always use polling (which is now reliably updated in the database)
  const pollingProgress = job?.progress ?? 0;
  const currentProgress = (hasReceivedUpdate && wsProgress > pollingProgress)
    ? wsProgress  // Use WebSocket if it's ahead (real-time)
    : pollingProgress;  // Otherwise use polling (reliable fallback)

  // Debug logging - now shows both WebSocket and polling data
  console.log('🎯 UI State:', {
    jobId,
    wsProgress,                        // Real-time from WebSocket
    wsStage,                           // Real-time from WebSocket
    wsStatus,                          // Real-time from WebSocket
    isConnected,                       // WebSocket connection status
    hasReceivedUpdate,                 // Has WebSocket received any updates?
    pollingProgress: job?.progress,    // Backup from polling
    pollingStatus: job?.status,        // Backup from polling
    displayProgress: currentProgress,  // What user sees
    displayStatus: currentStatus,      // What user sees (using smart logic)
  });

  // Determine current stage - prefer real-time WebSocket stage over calculated stage
  const getCurrentStage = (): string => {
    // If we have real-time stage from WebSocket, use it!
    if (wsStage) return wsStage;

    // Fallback: calculate from status and progress
    if (currentStatus === 'completed') return 'completed';
    if (currentStatus === 'failed') return 'failed';
    if (currentStatus === 'pending') return 'pending';

    // For processing status, determine stage from progress
    // If progress is 0 but status is "processing", assume we're in parsing stage
    if (currentStatus === 'processing' && currentProgress === 0) return 'parsing';
    if (currentProgress >= 0 && currentProgress < 10) return 'parsing';
    if (currentProgress >= 10 && currentProgress < 80) return 'translating';
    if (currentProgress >= 80 && currentProgress < 100) return 'reconstructing';
    if (currentProgress === 100) return 'completed';

    return 'parsing';
  };

  const currentStage = getCurrentStage();

  // Map stage to step index
  const getCurrentStepIndex = (): number => {
    if (!job) return 0;
    if (currentStatus === 'completed') return TRANSLATION_STEPS.length - 1;
    if (currentStatus === 'failed') return -1;

    const stageMap: Record<string, number> = {
      'pending': 0,
      'parsing': 1,
      'translating': 2,
      'reconstructing': 3,
      'finalizing': 4,
      'completed': 4,
    };

    return stageMap[currentStage] || 0;
  };

  const currentStepIndex = getCurrentStepIndex();

  const handleCancelJob = async () => {
    if (!confirm('Are you sure you want to cancel this translation job?')) {
      return;
    }

    setIsCancelling(true);
    try {
      const result = await cancelJob(jobId);
      if (result.success) {
        alert('Job cancelled successfully');
        refetch(); // Refresh job status
      } else {
        alert(result.error?.message || 'Failed to cancel job');
      }
    } catch (err) {
      alert('An error occurred while cancelling the job');
    } finally {
      setIsCancelling(false);
    }
  };

  const handleRegenerateSuccess = async () => {
    // Refetch job data to get new versions
    refetch();

    // Fetch updated job with versions
    try {
      const result = await getJob(jobId);
      if (result.success && result.data) {
        setJobWithVersions(result.data);
      }
    } catch (err) {
      console.error('Failed to fetch updated job versions:', err);
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-blue-50 via-white to-purple-50 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto"></div>
          <p className="mt-4 text-gray-600">Loading translation status...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-blue-50 via-white to-purple-50 flex items-center justify-center p-4">
        <div className="max-w-md w-full bg-white rounded-lg shadow-lg p-6">
          <div className="flex items-center justify-center w-12 h-12 bg-red-100 rounded-full mx-auto mb-4">
            <svg className="w-6 h-6 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </div>
          <h2 className="text-xl font-semibold text-center text-gray-800 mb-2">
            Error Loading Job
          </h2>
          <p className="text-center text-gray-600 mb-6">{error}</p>
          <button
            onClick={() => router.push('/')}
            className="w-full bg-blue-600 hover:bg-blue-700 text-white py-2 px-4 rounded-lg transition-colors"
          >
            Back to Home
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 via-white to-purple-50 py-8 px-4">
      <div className="max-w-4xl mx-auto">
        {/* Header */}
        <div className="mb-8">
          <button
            onClick={() => router.push('/')}
            className="text-blue-600 hover:text-blue-700 flex items-center mb-4"
          >
            <svg className="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
            </svg>
            Back to Home
          </button>
          <h1 className="text-3xl font-bold text-gray-800">
            Translation Progress
          </h1>
          <p className="text-gray-600 mt-2">
            Track your file translation in real-time
          </p>
        </div>

        {/* Steps Indicator */}
        <div className="bg-white rounded-lg shadow-md p-6 mb-6">
          <div className="relative">
            {/* Progress Line */}
            <div className="absolute top-5 left-0 right-0 h-0.5 bg-gray-200" style={{ zIndex: 0 }}>
              <div
                className="h-full bg-blue-600 transition-all duration-500"
                style={{
                  width: currentStatus === 'failed'
                    ? '0%'
                    : `${(currentStepIndex / (TRANSLATION_STEPS.length - 1)) * 100}%`
                }}
              />
            </div>

            {/* Steps */}
            <div className="relative flex justify-between" style={{ zIndex: 1 }}>
              {TRANSLATION_STEPS.map((step, index) => {
                const isCompleted = currentStepIndex > index;
                const isCurrent = currentStepIndex === index && currentStatus === 'processing';
                const isFailed = currentStatus === 'failed' && index <= currentStepIndex;

                return (
                  <div key={step.id} className="flex flex-col items-center" style={{ flex: 1 }}>
                    {/* Circle */}
                    <div
                      className={`w-10 h-10 rounded-full flex items-center justify-center border-2 transition-all duration-300 ${
                        isFailed
                          ? 'bg-red-100 border-red-500'
                          : isCompleted
                          ? 'bg-blue-600 border-blue-600'
                          : isCurrent
                          ? 'bg-blue-100 border-blue-600 animate-pulse'
                          : 'bg-white border-gray-300'
                      }`}
                    >
                      {isFailed ? (
                        <svg className="w-5 h-5 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                        </svg>
                      ) : isCompleted ? (
                        <svg className="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                        </svg>
                      ) : isCurrent ? (
                        <div className="w-3 h-3 bg-blue-600 rounded-full"></div>
                      ) : (
                        <div className="w-2 h-2 bg-gray-300 rounded-full"></div>
                      )}
                    </div>

                    {/* Label */}
                    <div className="mt-2 text-center">
                      <p
                        className={`text-sm font-medium ${
                          isFailed
                            ? 'text-red-600'
                            : isCompleted || isCurrent
                            ? 'text-blue-600'
                            : 'text-gray-500'
                        }`}
                      >
                        {step.label}
                      </p>
                      <p className="text-xs text-gray-500 mt-1 hidden sm:block">
                        {step.description}
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Pending State */}
        {currentStatus === 'pending' && (
          <div className="bg-white rounded-lg shadow-md p-6 mb-6">
            <div className="flex items-center justify-center mb-4">
              <div className="w-16 h-16 bg-yellow-100 rounded-full flex items-center justify-center">
                <svg className="w-8 h-8 text-yellow-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              </div>
            </div>
            <h3 className="text-xl font-semibold text-center text-gray-800 mb-2">
              Job Queued
            </h3>
            <p className="text-center text-gray-600">
              Your translation job is in the queue and will start processing shortly...
            </p>
          </div>
        )}

        {/* Failed State */}
        {currentStatus === 'failed' && (
          <div className="bg-white rounded-lg shadow-md p-6 mb-6">
            <div className="flex items-center justify-center mb-4">
              <div className="w-16 h-16 bg-red-100 rounded-full flex items-center justify-center">
                <svg className="w-8 h-8 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </div>
            </div>
            <h3 className="text-xl font-semibold text-center text-gray-800 mb-2">
              Translation Failed
            </h3>
            <p className="text-center text-gray-600 mb-4">
              {job?.error || 'An error occurred during translation'}
            </p>
            <div className="flex justify-center">
              <button
                onClick={() => router.push('/')}
                className="bg-blue-600 hover:bg-blue-700 text-white px-6 py-2 rounded-lg transition-colors"
              >
                Try Another File
              </button>
            </div>
          </div>
        )}

        {/* Live Translation Viewer - Show ONLY during active translation */}
        {currentStatus === 'processing' && currentStage === 'translating' && (
          <div className="bg-white rounded-lg shadow-md p-6 mb-6">
            <h3 className="text-lg font-semibold text-gray-800 mb-4 flex items-center">
              <svg className="w-5 h-5 mr-2 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
              </svg>
              Translation in Progress
            </h3>
            <LiveTranslationViewer jobId={jobId} />
          </div>
        )}

        {/* Connection Status Banner (only shown when disconnected) */}
        {!isConnected && currentStatus === 'processing' && (
          <div className="bg-yellow-50 border-l-4 border-yellow-400 p-4 mb-4 rounded-r-lg">
            <div className="flex items-center">
              <svg className="animate-spin h-5 w-5 mr-3 text-yellow-600" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
              </svg>
              <div>
                <p className="text-sm font-medium text-yellow-800">
                  Real-time updates temporarily unavailable
                </p>
                <p className="text-xs text-yellow-700 mt-1">
                  Using polling updates (refreshing every 2 seconds)
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Progress Bar with Percentage */}
        {currentStatus === 'processing' && (
          <div className="bg-white rounded-lg shadow-md p-6 mb-6">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-3">
                <h3 className="text-lg font-semibold text-gray-800">
                  {TRANSLATION_STEPS[currentStepIndex]?.label || 'Processing'}
                </h3>
                {/* Real-time indicator */}
                {isConnected && (
                  <div className="flex items-center text-xs text-green-600 bg-green-50 px-2 py-1 rounded-full">
                    <span className="w-2 h-2 bg-green-500 rounded-full mr-1.5 animate-pulse"></span>
                    Live
                  </div>
                )}
              </div>
              <span className="text-2xl font-bold text-blue-600">
                {Math.round(currentProgress)}%
              </span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-4 overflow-hidden relative">
              <div
                className="bg-gradient-to-r from-blue-500 to-blue-600 h-full transition-all duration-300 ease-out rounded-full relative overflow-hidden"
                style={{ width: `${currentProgress}%` }}
              >
                {/* Animated shimmer effect for active progress */}
                <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/30 to-transparent animate-shimmer"></div>
              </div>
            </div>
            <p className="text-sm text-gray-600 mt-2 text-center">
              {TRANSLATION_STEPS[currentStepIndex]?.description || 'Processing your file...'}
            </p>
            {/* Show current stage details */}
            {wsStage && (
              <p className="text-xs text-gray-500 mt-2 text-center">
                Current stage: <span className="font-medium">{wsStage}</span>
              </p>
            )}
          </div>
        )}

        {/* Job Details */}
        {currentStatus !== 'completed' && (
          <div className="bg-white rounded-lg shadow-md p-6 mb-6">
            <h3 className="text-lg font-semibold text-gray-800 mb-4">Job Details</h3>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-600">File:</span>
                <span className="text-gray-900 font-medium truncate ml-2">{job?.fileName}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Translation:</span>
                <span className="text-gray-900">{job?.sourceLanguage || '🌍 Auto-detect'} → {job?.targetLanguage}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Status:</span>
                <span className={`font-medium ${
                  currentStatus === 'processing' ? 'text-blue-600' :
                  currentStatus === 'completed' ? 'text-green-600' :
                  currentStatus === 'failed' ? 'text-red-600' :
                  'text-gray-600'
                }`}>
                  {currentStatus.charAt(0).toUpperCase() + currentStatus.slice(1)}
                </span>
              </div>
              {currentStatus === 'processing' && (
                <div className="flex justify-between">
                  <span className="text-gray-600">Current Stage:</span>
                  <span className="text-blue-600 font-medium">
                    {TRANSLATION_STEPS[currentStepIndex]?.label || 'Processing'}
                  </span>
                </div>
              )}
              {jobWithVersions?.modified_segments_count && jobWithVersions.modified_segments_count > 0 && (
                <div className="flex justify-between">
                  <span className="text-gray-600">Modified Segments:</span>
                  <span className="text-orange-600 font-medium">
                    {jobWithVersions.modified_segments_count} (pending regeneration)
                  </span>
                </div>
              )}
              {jobWithVersions?.current_version && jobWithVersions.current_version > 1 && (
                <div className="flex justify-between">
                  <span className="text-gray-600">Current Version:</span>
                  <span className="text-blue-600 font-medium">
                    Version {jobWithVersions.current_version}
                  </span>
                </div>
              )}
            </div>

            {/* Cancel Button - Only show for pending or processing jobs */}
            {(currentStatus === 'pending' || currentStatus === 'processing') && (
              <div className="mt-4 pt-4 border-t border-gray-200">
                <button
                  onClick={handleCancelJob}
                  disabled={isCancelling}
                  className="w-full py-2 px-4 rounded-lg font-medium text-red-600 bg-red-50 hover:bg-red-100 border border-red-200 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {isCancelling ? (
                    <span className="flex items-center justify-center">
                      <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-red-600" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                      </svg>
                      Cancelling...
                    </span>
                  ) : (
                    <span className="flex items-center justify-center">
                      <svg className="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                      </svg>
                      Cancel Job
                    </span>
                  )}
                </button>
              </div>
            )}
          </div>
        )}

        {/* Download Section with Review Button */}
        {currentStatus === 'completed' && (
          <>
            <div className="bg-white rounded-lg shadow-md p-6 mb-6">
              <div className="flex items-center justify-center mb-4">
                <div className="w-16 h-16 bg-green-100 rounded-full flex items-center justify-center">
                  <svg className="w-8 h-8 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                  </svg>
                </div>
              </div>
              <h2 className="text-2xl font-bold text-center text-gray-800 mb-2">
                Translation Complete!
              </h2>
              <p className="text-center text-gray-600 mb-6">
                Your file has been successfully translated and is ready to download.
              </p>

              {/* Action Buttons */}
              <div className="space-y-3">
                <button
                  onClick={() => setShowReviewModal(true)}
                  className="w-full py-3 px-6 rounded-lg font-semibold text-blue-600 bg-blue-50 hover:bg-blue-100 border-2 border-blue-200 transition-all duration-200 transform hover:scale-105"
                >
                  <span className="flex items-center justify-center">
                    <svg className="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                    </svg>
                    Review & Edit Translation
                  </span>
                </button>

                {/* Show simple download button if no versions, otherwise show version selector */}
                {(!jobWithVersions?.versions || jobWithVersions.versions.length <= 1) && (
                  <DownloadButton jobId={jobId} />
                )}
              </div>
            </div>

            {/* Version Selector - shown when multiple versions exist */}
            {jobWithVersions?.versions && jobWithVersions.versions.length > 1 && (
              <VersionSelector
                versions={jobWithVersions.versions}
                fileName={job?.fileName || 'file'}
                jobId={jobId}
                currentVersion={jobWithVersions.current_version}
              />
            )}
          </>
        )}

        {/* Translation Review Modal */}
        <TranslationReviewModal
          jobId={jobId}
          isOpen={showReviewModal}
          onClose={() => setShowReviewModal(false)}
          onRegenerateSuccess={handleRegenerateSuccess}
        />

        {/* Translate Another File */}
        <div className="text-center">
          <button
            onClick={() => router.push('/')}
            className="text-blue-600 hover:text-blue-700 font-medium inline-flex items-center"
          >
            <svg className="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
            </svg>
            Translate Another File
          </button>
        </div>
      </div>
    </div>
  );
}
