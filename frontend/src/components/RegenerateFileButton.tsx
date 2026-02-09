'use client';

import { useState } from 'react';
import { useFileRegenerate } from '@/hooks/useFileRegenerate';

interface RegenerateFileButtonProps {
  jobId: string;
  modifiedCount: number;
  onRegenerateSuccess: () => void;
}

export default function RegenerateFileButton({
  jobId,
  modifiedCount,
  onRegenerateSuccess,
}: RegenerateFileButtonProps) {
  const { regenerate, isRegenerating } = useFileRegenerate();
  const [showSuccessMessage, setShowSuccessMessage] = useState(false);

  const handleRegenerate = async () => {
    const success = await regenerate(jobId);

    if (success) {
      setShowSuccessMessage(true);
      setTimeout(() => setShowSuccessMessage(false), 3000);
      onRegenerateSuccess();
    }
  };

  const isDisabled = modifiedCount === 0 || isRegenerating;

  return (
    <div className="relative">
      <button
        onClick={handleRegenerate}
        disabled={isDisabled}
        className={`
          relative inline-flex items-center justify-center px-6 py-3 rounded-lg font-semibold
          transition-all duration-200 transform
          ${
            isDisabled
              ? 'bg-gray-300 text-gray-500 cursor-not-allowed'
              : 'bg-gradient-to-r from-green-500 to-green-600 text-white hover:from-green-600 hover:to-green-700 hover:scale-105 shadow-lg hover:shadow-xl'
          }
        `}
      >
        {isRegenerating ? (
          <>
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
            Regenerating File...
          </>
        ) : (
          <>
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
                d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12"
              />
            </svg>
            Re-generate File
            {modifiedCount > 0 && (
              <span className="ml-2 px-2 py-0.5 bg-white/20 rounded-full text-xs font-bold">
                {modifiedCount} {modifiedCount === 1 ? 'change' : 'changes'}
              </span>
            )}
          </>
        )}
      </button>

      {/* Success Message */}
      {showSuccessMessage && (
        <div className="absolute top-full left-1/2 transform -translate-x-1/2 mt-2 bg-green-100 border border-green-400 text-green-700 px-4 py-2 rounded-lg shadow-lg animate-fade-in">
          <div className="flex items-center">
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
                d="M5 13l4 4L19 7"
              />
            </svg>
            <span className="font-medium">New version created successfully!</span>
          </div>
        </div>
      )}
    </div>
  );
}
