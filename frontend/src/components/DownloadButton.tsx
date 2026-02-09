'use client';

import { useState } from 'react';
import { useJobStatus } from '@/hooks/useJobStatus';
import { downloadFile } from '@/services/api';

interface DownloadButtonProps {
  jobId: string;
}

export default function DownloadButton({ jobId }: DownloadButtonProps) {
  const { job } = useJobStatus(jobId);
  const [isDownloading, setIsDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [downloadSuccess, setDownloadSuccess] = useState(false);

  const handleDownload = async () => {
    if (!job || job.status !== 'completed') {
      return;
    }

    setIsDownloading(true);
    setDownloadError(null);
    setDownloadSuccess(false);

    try {
      await downloadFile(jobId, job.fileName);
      setDownloadSuccess(true);
      setTimeout(() => setDownloadSuccess(false), 3000);
    } catch (error) {
      setDownloadError(
        error instanceof Error ? error.message : 'Download failed'
      );
    } finally {
      setIsDownloading(false);
    }
  };

  if (!job || job.status !== 'completed') {
    return null;
  }

  return (
    <div className="space-y-4">
      {/* Download Button */}
      <button
        onClick={handleDownload}
        disabled={isDownloading}
        className={`w-full py-3 px-6 rounded-lg font-semibold text-white transition-all ${
          isDownloading
            ? 'bg-gray-400 cursor-not-allowed'
            : 'bg-green-600 hover:bg-green-700 active:scale-95'
        }`}
      >
        {isDownloading ? (
          <span className="flex items-center justify-center">
            <svg
              className="animate-spin -ml-1 mr-3 h-5 w-5 text-white"
              xmlns="http://www.w3.org/2000/svg"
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
              ></circle>
              <path
                className="opacity-75"
                fill="currentColor"
                d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
              ></path>
            </svg>
            Downloading...
          </span>
        ) : (
          <span className="flex items-center justify-center">
            <svg
              className="w-5 h-5 mr-2"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"
              />
            </svg>
            Download Translated File
          </span>
        )}
      </button>

      {/* Success Message */}
      {downloadSuccess && (
        <div className="p-3 bg-green-50 border border-green-200 rounded-lg">
          <p className="text-green-800 text-sm text-center flex items-center justify-center">
            <svg
              className="w-5 h-5 mr-2"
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
            Download started successfully!
          </p>
        </div>
      )}

      {/* Error Message */}
      {downloadError && (
        <div className="p-3 bg-red-50 border border-red-200 rounded-lg">
          <p className="text-red-800 text-sm">{downloadError}</p>
        </div>
      )}

      {/* File Info */}
      <div className="p-4 bg-gray-50 border border-gray-200 rounded-lg">
        <div className="space-y-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="text-gray-600">File Name:</span>
            <span className="text-gray-900 font-medium truncate ml-2">
              {job.fileName}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-gray-600">Translation:</span>
            <span className="text-gray-900">
              {job.sourceLanguage || '🌍 Auto-detect'} → {job.targetLanguage}
            </span>
          </div>
          <div className="pt-2 border-t border-gray-300">
            <p className="text-xs text-gray-500 text-center">
              Files are available for 24 hours
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
