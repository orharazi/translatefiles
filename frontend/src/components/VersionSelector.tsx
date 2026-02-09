'use client';

import { useState } from 'react';
import { FileVersion } from '@/types';
import { downloadFileVersion } from '@/services/api';

interface VersionSelectorProps {
  versions: FileVersion[];
  fileName: string;
  jobId: string;
  currentVersion?: number;
}

export default function VersionSelector({
  versions,
  fileName,
  jobId,
  currentVersion,
}: VersionSelectorProps) {
  const [selectedVersion, setSelectedVersion] = useState(
    currentVersion || versions[versions.length - 1]?.version_number || 1
  );
  const [isDownloading, setIsDownloading] = useState(false);

  const handleDownload = async (version: number) => {
    setIsDownloading(true);
    try {
      await downloadFileVersion(jobId, fileName, version);
    } catch (error) {
      alert('Failed to download file: ' + (error instanceof Error ? error.message : 'Unknown error'));
    } finally {
      setIsDownloading(false);
    }
  };

  const formatDate = (dateString: string): string => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const getVersionLabel = (version: FileVersion): string => {
    if (version.is_original) {
      return 'Version 1 (Original)';
    }
    return `Version ${version.version_number}`;
  };

  if (!versions || versions.length === 0) {
    return null;
  }

  // Sort versions by version number (descending - newest first)
  const sortedVersions = [...versions].sort((a, b) => b.version_number - a.version_number);
  const selectedVersionData = sortedVersions.find((v) => v.version_number === selectedVersion);

  return (
    <div className="bg-white rounded-lg shadow-md p-6">
      <h3 className="text-lg font-semibold text-gray-800 mb-4 flex items-center">
        <svg
          className="w-5 h-5 mr-2 text-blue-600"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
          />
        </svg>
        File Versions ({versions.length})
      </h3>

      {/* Version Tabs/Selector */}
      <div className="mb-4">
        <div className="flex flex-wrap gap-2">
          {sortedVersions.map((version) => {
            const isSelected = version.version_number === selectedVersion;
            const isLatest = version.version_number === sortedVersions[0].version_number;

            return (
              <button
                key={version.version_number}
                onClick={() => setSelectedVersion(version.version_number)}
                className={`
                  relative px-4 py-2 rounded-lg font-medium text-sm transition-all
                  ${
                    isSelected
                      ? 'bg-blue-600 text-white shadow-md'
                      : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                  }
                `}
              >
                {getVersionLabel(version)}
                {isLatest && !version.is_original && (
                  <span className="absolute -top-2 -right-2 px-2 py-0.5 bg-green-500 text-white text-xs rounded-full">
                    Latest
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Selected Version Info */}
      {selectedVersionData && (
        <div className="bg-gradient-to-br from-blue-50 to-indigo-50 rounded-lg p-4 mb-4">
          <div className="space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-gray-600 font-medium">Version:</span>
              <span className="text-gray-900 font-semibold">
                {getVersionLabel(selectedVersionData)}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-600 font-medium">Created:</span>
              <span className="text-gray-900">{formatDate(selectedVersionData.created_at)}</span>
            </div>
            {!selectedVersionData.is_original && (
              <div className="flex justify-between">
                <span className="text-gray-600 font-medium">Modified Segments:</span>
                <span className="text-blue-600 font-semibold">
                  {selectedVersionData.modified_segments_count}
                </span>
              </div>
            )}
            {selectedVersionData.is_original && (
              <div className="mt-2 pt-2 border-t border-blue-200">
                <p className="text-xs text-gray-600 italic">
                  This is the original translated file before any modifications.
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Download Button */}
      <button
        onClick={() => handleDownload(selectedVersion)}
        disabled={isDownloading}
        className="w-full py-3 px-6 rounded-lg font-semibold text-white bg-gradient-to-r from-blue-500 to-blue-600 hover:from-blue-600 hover:to-blue-700 transition-all duration-200 transform hover:scale-105 shadow-lg hover:shadow-xl disabled:opacity-50 disabled:cursor-not-allowed disabled:transform-none"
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
            Download Version {selectedVersion}
          </span>
        )}
      </button>

      {/* Version History List */}
      {versions.length > 1 && (
        <div className="mt-6 pt-6 border-t border-gray-200">
          <h4 className="text-sm font-semibold text-gray-700 mb-3">Version History</h4>
          <div className="space-y-2">
            {sortedVersions.map((version) => (
              <div
                key={version.version_number}
                className="flex items-center justify-between p-2 bg-gray-50 rounded-lg text-xs"
              >
                <div className="flex items-center">
                  <div
                    className={`w-2 h-2 rounded-full mr-2 ${
                      version.version_number === sortedVersions[0].version_number
                        ? 'bg-green-500'
                        : 'bg-gray-400'
                    }`}
                  ></div>
                  <span className="font-medium text-gray-700">
                    {getVersionLabel(version)}
                  </span>
                </div>
                <span className="text-gray-500">{formatDate(version.created_at)}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
