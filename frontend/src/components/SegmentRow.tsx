'use client';

import { useState } from 'react';
import { TranslationSegment } from '@/types';
import { LANGUAGES } from '@/utils/constants';
import { useSegmentUpdate } from '@/hooks/useSegmentUpdate';

interface SegmentRowProps {
  segment: TranslationSegment;
  index: number;
  totalSegments: number;
  jobId: string;
  sourceLanguage: string | null;
  onSegmentUpdated: (segmentId: string, newTranslation: string, targetLanguage: string) => void;
}

export default function SegmentRow({
  segment,
  index,
  totalSegments,
  jobId,
  sourceLanguage,
  onSegmentUpdated,
}: SegmentRowProps) {
  // Initialize with detected language (source), not target language
  const [selectedLanguage, setSelectedLanguage] = useState(segment.detected_language || sourceLanguage || 'en');
  const [currentTranslation, setCurrentTranslation] = useState(segment.translated_text);
  const [isLoadingSegment, setIsLoadingSegment] = useState(false);
  const { updateLanguage, retranslate, isUpdating } = useSegmentUpdate();

  const handleLanguageChange = async (newLanguage: string) => {
    if (newLanguage === selectedLanguage) return;

    setSelectedLanguage(newLanguage);
    setIsLoadingSegment(true);

    const result = await updateLanguage(jobId, segment.segment_id, newLanguage);

    if (result) {
      // Update with new translation from API response
      setCurrentTranslation(result.translated_text);
      onSegmentUpdated(segment.segment_id, result.translated_text, newLanguage);
    }

    setIsLoadingSegment(false);
  };

  const handleRetranslate = async () => {
    setIsLoadingSegment(true);

    const result = await retranslate(jobId, segment.segment_id, selectedLanguage);

    if (result) {
      // Update with re-translated text from API response
      setCurrentTranslation(result.translated_text);
      onSegmentUpdated(segment.segment_id, result.translated_text, selectedLanguage);
    }

    setIsLoadingSegment(false);
  };

  const getLanguageName = (code: string | null): string => {
    if (!code) return 'Auto-detect';
    const language = LANGUAGES.find((lang) => lang.code === code);
    return language ? language.name : code.toUpperCase();
  };

  return (
    <div className="border border-gray-200 rounded-lg overflow-hidden hover:shadow-md transition-shadow">
      {/* Segment Header */}
      <div className="bg-gradient-to-r from-gray-50 to-gray-100 px-4 py-3 border-b border-gray-200 flex items-center justify-between">
        <h4 className="font-semibold text-gray-800">
          Segment {index + 1} of {totalSegments}
        </h4>
        {segment.is_modified && (
          <span className="px-2 py-1 bg-blue-100 text-blue-700 text-xs font-medium rounded">
            Modified
          </span>
        )}
      </div>

      {/* Segment Content */}
      <div className="grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-gray-200">
        {/* Original Text with Language Selector */}
        <div className="p-4 bg-white">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <h5 className="text-sm font-semibold text-gray-700 flex items-center">
                <svg
                  className="w-4 h-4 mr-1.5 text-gray-500"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
                  />
                </svg>
                Original
              </h5>

              {/* Source Language Selector - User can correct the detected language */}
              <select
                value={selectedLanguage}
                onChange={(e) => handleLanguageChange(e.target.value)}
                disabled={isLoadingSegment || isUpdating}
                className="text-xs border border-gray-300 rounded px-2 py-1 bg-white text-gray-700 font-medium hover:border-gray-400 focus:outline-none focus:ring-2 focus:ring-gray-500 disabled:opacity-50 disabled:cursor-not-allowed"
                title="Correct source language and re-translate"
              >
                {LANGUAGES.map((lang) => (
                  <option key={lang.code} value={lang.code}>
                    {lang.flag} {lang.name}
                  </option>
                ))}
              </select>

              {/* Re-translate Button */}
              <button
                onClick={handleRetranslate}
                disabled={isLoadingSegment || isUpdating}
                className="p-1 text-gray-600 hover:text-gray-700 hover:bg-gray-100 rounded transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                title="Re-translate this segment"
              >
                <svg
                  className={`w-4 h-4 ${isLoadingSegment ? 'animate-spin' : ''}`}
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"
                  />
                </svg>
              </button>
            </div>

            <span className="text-xs text-gray-500">{segment.original_text.length} chars</span>
          </div>

          {/* Loading Indicator */}
          {isLoadingSegment && (
            <div className="mb-3 flex items-center justify-center py-2 bg-gray-100 rounded-lg">
              <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-gray-600 mr-2"></div>
              <span className="text-xs text-gray-700 font-medium">Re-translating with corrected source language...</span>
            </div>
          )}

          {segment.detected_language && (
            <div className="mb-2 px-2 py-1 bg-green-50 border border-green-200 rounded inline-block">
              <span className="text-xs text-green-700 font-medium">
                Detected: {segment.detected_language.toUpperCase()}
                {segment.language_confidence
                  ? ` (${(segment.language_confidence * 100).toFixed(0)}% confidence)`
                  : ''}
              </span>
            </div>
          )}

          <div className="prose prose-sm max-w-none">
            <p className="text-gray-700 whitespace-pre-wrap leading-relaxed text-sm">
              {segment.original_text}
            </p>
          </div>
        </div>

        {/* Translated Text */}
        <div className="p-4 bg-gradient-to-br from-blue-50/30 to-indigo-50/30">
          <div className="flex items-center justify-between mb-3">
            <h5 className="text-sm font-semibold text-blue-800 flex items-center">
              <svg
                className="w-4 h-4 mr-1.5 text-blue-600"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M3 5h12M9 3v2m1.048 9.5A18.022 18.022 0 016.412 9m6.088 9h7M11 21l5-10 5 10M12.751 5C11.783 10.77 8.07 15.61 3 18.129"
                />
              </svg>
              Translated
              {segment.target_language && (
                <span className="ml-2 px-2 py-0.5 bg-blue-100 text-blue-700 text-xs font-medium rounded">
                  {segment.target_language.toUpperCase()}
                </span>
              )}
            </h5>

            <span className="text-xs text-blue-600">{currentTranslation.length} chars</span>
          </div>

          {/* Skeleton Loader During Re-translation */}
          {isLoadingSegment ? (
            <div className="animate-pulse space-y-3">
              <div className="h-4 bg-blue-200 rounded w-full"></div>
              <div className="h-4 bg-blue-200 rounded w-5/6"></div>
              <div className="h-4 bg-blue-200 rounded w-4/6"></div>
            </div>
          ) : (
            <div className="prose prose-sm max-w-none">
              <p className="text-gray-700 whitespace-pre-wrap leading-relaxed text-sm">
                {currentTranslation || (
                  <span className="text-gray-400 italic">No translation available</span>
                )}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
