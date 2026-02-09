'use client';

import { useEffect, useState } from 'react';
import { useProgress } from '@/hooks/useProgress';
import { useJobStatus } from '@/hooks/useJobStatus';
import { JobStatus } from '@/types';

interface ProgressTrackerProps {
  jobId: string;
}

export default function ProgressTracker({ jobId }: ProgressTrackerProps) {
  const { progress, stage, isConnected } = useProgress(jobId);
  const { job, isLoading, error } = useJobStatus(jobId);
  const [showDetails, setShowDetails] = useState(false);

  const getStatusColor = (status: JobStatus) => {
    switch (status) {
      case 'pending':
        return 'text-yellow-600 bg-yellow-50 border-yellow-200';
      case 'processing':
        return 'text-blue-600 bg-blue-50 border-blue-200';
      case 'completed':
        return 'text-green-600 bg-green-50 border-green-200';
      case 'failed':
        return 'text-red-600 bg-red-50 border-red-200';
      default:
        return 'text-gray-600 bg-gray-50 border-gray-200';
    }
  };

  const getStatusIcon = (status: JobStatus) => {
    switch (status) {
      case 'pending':
        return (
          <svg
            className="w-5 h-5"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"
            />
          </svg>
        );
      case 'processing':
        return (
          <svg
            className="w-5 h-5 animate-spin"
            fill="none"
            viewBox="0 0 24 24"
          >
            <circle
              className="opacity-25"
              cx="12"
              cy="12"
              r="10"
              stroke="currentColor"
              strokeWidth="4"
            />
            <path
              className="opacity-75"
              fill="currentColor"
              d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
            />
          </svg>
        );
      case 'completed':
        return (
          <svg
            className="w-5 h-5"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"
            />
          </svg>
        );
      case 'failed':
        return (
          <svg
            className="w-5 h-5"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z"
            />
          </svg>
        );
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-4 bg-red-50 border border-red-200 rounded-lg">
        <p className="text-red-800 text-sm">Error: {error}</p>
      </div>
    );
  }

  if (!job) {
    return null;
  }

  return (
    <div className="space-y-4">
      {/* Status Header */}
      <div
        className={`p-4 border rounded-lg ${getStatusColor(job.status)}`}
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            {getStatusIcon(job.status)}
            <div>
              <p className="font-semibold capitalize">{job.status}</p>
              {stage && job.status === 'processing' && (
                <p className="text-sm opacity-80">{stage}</p>
              )}
            </div>
          </div>
          <div className="text-right">
            <p className="text-2xl font-bold">{progress}%</p>
            {!isConnected && job.status === 'processing' && (
              <p className="text-xs opacity-70">Reconnecting...</p>
            )}
          </div>
        </div>
      </div>

      {/* Progress Bar */}
      {job.status === 'processing' && (
        <div className="w-full bg-gray-200 rounded-full h-3 overflow-hidden">
          <div
            className="bg-blue-600 h-full transition-all duration-500 ease-out rounded-full"
            style={{ width: `${progress}%` }}
          />
        </div>
      )}

      {/* Job Details */}
      <div className="border border-gray-200 rounded-lg overflow-hidden">
        <button
          onClick={() => setShowDetails(!showDetails)}
          className="w-full px-4 py-3 bg-gray-50 hover:bg-gray-100 transition-colors flex items-center justify-between"
        >
          <span className="text-sm font-medium text-gray-700">
            Job Details
          </span>
          <svg
            className={`w-5 h-5 text-gray-500 transition-transform ${
              showDetails ? 'transform rotate-180' : ''
            }`}
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M19 9l-7 7-7-7"
            />
          </svg>
        </button>

        {showDetails && (
          <div className="p-4 space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-gray-600">Job ID:</span>
              <span className="text-gray-900 font-mono text-xs">{job.id}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-600">File Name:</span>
              <span className="text-gray-900 truncate ml-2">{job.fileName}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-600">Languages:</span>
              <span className="text-gray-900">
                {job.sourceLanguage || '🌍 Auto-detect'} → {job.targetLanguage}
              </span>
            </div>
            {job.estimatedTime && job.status === 'pending' && (
              <div className="flex justify-between">
                <span className="text-gray-600">Estimated Time:</span>
                <span className="text-gray-900">
                  {Math.ceil(job.estimatedTime / 60)} minutes
                </span>
              </div>
            )}
            {job.error && (
              <div className="pt-2 border-t border-gray-200">
                <p className="text-red-600 text-xs">{job.error}</p>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Completion Message */}
      {job.status === 'completed' && (
        <div className="p-4 bg-green-50 border border-green-200 rounded-lg">
          <p className="text-green-800 font-medium text-center">
            Translation completed successfully!
          </p>
        </div>
      )}

      {/* Failed Message */}
      {job.status === 'failed' && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-lg">
          <p className="text-red-800 font-medium">Translation failed</p>
          {job.error && <p className="text-red-600 text-sm mt-1">{job.error}</p>}
        </div>
      )}
    </div>
  );
}
