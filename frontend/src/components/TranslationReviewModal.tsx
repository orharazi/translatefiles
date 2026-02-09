'use client';

import { useState, useEffect } from 'react';
import { TranslationData, ApiResponse, TranslationSegment } from '@/types';
import SegmentRow from './SegmentRow';
import RegenerateFileButton from './RegenerateFileButton';

interface TranslationReviewModalProps {
  jobId: string;
  isOpen: boolean;
  onClose: () => void;
  onRegenerateSuccess?: () => void;
}

interface TranslationPart {
  index: number;
  original: string;
  translated: string;
  detected_language?: string | null;
  language_confidence?: number;
}

export default function TranslationReviewModal({
  jobId,
  isOpen,
  onClose,
  onRegenerateSuccess,
}: TranslationReviewModalProps) {
  const [data, setData] = useState<TranslationData | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [parts, setParts] = useState<TranslationPart[]>([]);
  const [selectedPartIndex, setSelectedPartIndex] = useState<number | null>(null);
  const [viewMode, setViewMode] = useState<'parts' | 'full'>('parts');
  const [segments, setSegments] = useState<TranslationSegment[]>([]);
  const [modifiedSegmentsCount, setModifiedSegmentsCount] = useState(0);

  useEffect(() => {
    if (isOpen && jobId) {
      fetchTranslationData();
    }
  }, [isOpen, jobId]);

  useEffect(() => {
    if (data) {
      // If we have segment-level data with detected languages, use it
      if (data.segments && data.segments.length > 0) {
        setSegments(data.segments);
        const translationParts: TranslationPart[] = data.segments.map((segment, index) => ({
          index: index + 1,
          original: segment.original_text,
          translated: segment.translated_text,
          detected_language: segment.detected_language,
          language_confidence: segment.language_confidence,
        }));
        setParts(translationParts);
      } else {
        // Fallback: Split text into logical parts (paragraphs or sentences)
        const originalParts = splitIntoParts(data.original_text);
        const translatedParts = splitIntoParts(data.translated_text);

        // Match parts (handle length differences gracefully)
        const maxParts = Math.max(originalParts.length, translatedParts.length);
        const translationParts: TranslationPart[] = [];

        for (let i = 0; i < maxParts; i++) {
          translationParts.push({
            index: i + 1,
            original: originalParts[i] || '',
            translated: translatedParts[i] || '',
          });
        }

        setParts(translationParts);
      }
    }
  }, [data]);

  const splitIntoParts = (text: string): string[] => {
    // Split by double newlines (paragraphs) or single newlines if no paragraphs
    let parts = text.split(/\n\n+/);

    if (parts.length === 1) {
      // No paragraphs, split by single newlines
      parts = text.split(/\n/);
    }

    // Filter out empty parts
    return parts.filter(p => p.trim().length > 0);
  };

  const fetchTranslationData = async () => {
    setIsLoading(true);
    setError(null);

    try {
      const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
      const response = await fetch(`${API_BASE_URL}/api/v1/jobs/${jobId}/translation`);

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail?.message || 'Failed to load translation');
      }

      const data: TranslationData = await response.json();
      setData(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error occurred');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSegmentUpdated = (
    segmentId: string,
    newTranslation: string,
    targetLanguage: string
  ) => {
    // Update the segment in state
    setSegments((prevSegments) =>
      prevSegments.map((segment) =>
        segment.segment_id === segmentId
          ? { ...segment, translated_text: newTranslation, target_language: targetLanguage, is_modified: true }
          : segment
      )
    );

    // Increment modified count
    setModifiedSegmentsCount((prev) => prev + 1);
  };

  const handleRegenerateSuccess = () => {
    // Reset modified count
    setModifiedSegmentsCount(0);

    // Mark all segments as unmodified
    setSegments((prevSegments) =>
      prevSegments.map((segment) => ({ ...segment, is_modified: false }))
    );

    // Notify parent component if callback provided
    if (onRegenerateSuccess) {
      onRegenerateSuccess();
    }

    // Optionally refetch data to get latest version
    fetchTranslationData();
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black bg-opacity-50 transition-opacity"
        onClick={onClose}
      />

      {/* Modal */}
      <div className="flex min-h-full items-center justify-center p-4">
        <div className="relative bg-white rounded-xl shadow-2xl max-w-7xl w-full max-h-[90vh] overflow-hidden">
          {/* Header */}
          <div className="flex items-center justify-between p-6 border-b border-gray-200 bg-gradient-to-r from-blue-50 to-indigo-50">
            <div className="flex-1">
              <h2 className="text-2xl font-bold text-gray-900 flex items-center">
                <svg className="w-6 h-6 mr-2 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                </svg>
                Translation Review
              </h2>
              {data && (
                <div className="flex items-center gap-4 mt-2">
                  <p className="text-sm text-gray-600 flex items-center">
                    <span className="inline-block px-2 py-0.5 rounded bg-blue-100 text-blue-700 text-xs font-medium mr-2">
                      {data.source_language || '🌍 Auto-detect'}
                    </span>
                    <svg className="w-4 h-4 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                    </svg>
                    <span className="inline-block px-2 py-0.5 rounded bg-indigo-100 text-indigo-700 text-xs font-medium ml-2">
                      {data.target_language}
                    </span>
                  </p>

                  {/* View Mode Toggle */}
                  <div className="flex items-center gap-2 ml-auto">
                    <button
                      onClick={() => setViewMode('parts')}
                      className={`px-3 py-1 rounded-md text-sm font-medium transition-colors ${
                        viewMode === 'parts'
                          ? 'bg-blue-600 text-white'
                          : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
                      }`}
                    >
                      Parts View
                    </button>
                    <button
                      onClick={() => setViewMode('full')}
                      className={`px-3 py-1 rounded-md text-sm font-medium transition-colors ${
                        viewMode === 'full'
                          ? 'bg-blue-600 text-white'
                          : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
                      }`}
                    >
                      Full View
                    </button>
                  </div>
                </div>
              )}
            </div>
            <button
              onClick={onClose}
              className="text-gray-400 hover:text-gray-600 transition-colors p-2 rounded-lg hover:bg-gray-100"
            >
              <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>

          {/* Content */}
          <div className="p-6 overflow-y-auto max-h-[calc(90vh-180px)]">
            {isLoading && (
              <div className="flex flex-col items-center justify-center py-12">
                <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mb-4"></div>
                <p className="text-gray-600">Loading translation data...</p>
              </div>
            )}

            {error && (
              <div className="p-4 bg-red-50 border border-red-200 rounded-lg flex items-start">
                <svg className="w-5 h-5 text-red-600 mt-0.5 mr-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                <div>
                  <h3 className="text-red-800 font-semibold">Error Loading Translation</h3>
                  <p className="text-red-700 text-sm mt-1">{error}</p>
                </div>
              </div>
            )}

            {/* Regenerate File Button - shown when segments are modified */}
            {data && segments.length > 0 && modifiedSegmentsCount > 0 && (
              <div className="mb-6 p-4 bg-gradient-to-r from-green-50 to-emerald-50 border-2 border-green-200 rounded-lg">
                <div className="flex items-center justify-between mb-3">
                  <div>
                    <h4 className="text-lg font-semibold text-gray-800 flex items-center">
                      <svg className="w-5 h-5 mr-2 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                      </svg>
                      Ready to Regenerate
                    </h4>
                    <p className="text-sm text-gray-600 mt-1">
                      You have made {modifiedSegmentsCount} {modifiedSegmentsCount === 1 ? 'change' : 'changes'}. Click below to create a new version with your modifications.
                    </p>
                  </div>
                </div>
                <RegenerateFileButton
                  jobId={jobId}
                  modifiedCount={modifiedSegmentsCount}
                  onRegenerateSuccess={handleRegenerateSuccess}
                />
              </div>
            )}

            {data && viewMode === 'parts' && segments.length > 0 && (
              <div className="space-y-4">
                <div className="flex items-center justify-between mb-4">
                  <p className="text-sm text-gray-600">
                    {segments.length} {segments.length === 1 ? 'segment' : 'segments'} found
                  </p>
                </div>

                {segments.map((segment, index) => (
                  <SegmentRow
                    key={segment.segment_id}
                    segment={segment}
                    index={index}
                    totalSegments={segments.length}
                    jobId={jobId}
                    sourceLanguage={data.source_language}
                    onSegmentUpdated={handleSegmentUpdated}
                  />
                ))}
              </div>
            )}

            {data && viewMode === 'parts' && segments.length === 0 && (
              <div className="space-y-4">
                <div className="flex items-center justify-between mb-4">
                  <p className="text-sm text-gray-600">
                    {parts.length} {parts.length === 1 ? 'part' : 'parts'} found
                  </p>
                  {selectedPartIndex !== null && (
                    <button
                      onClick={() => setSelectedPartIndex(null)}
                      className="text-sm text-blue-600 hover:text-blue-700 font-medium"
                    >
                      Show All Parts
                    </button>
                  )}
                </div>

                {(selectedPartIndex !== null ? [parts[selectedPartIndex]] : parts).map((part, idx) => {
                  const partIndex = selectedPartIndex !== null ? selectedPartIndex : idx;
                  return (
                    <div
                      key={partIndex}
                      className="border border-gray-200 rounded-lg overflow-hidden hover:shadow-md transition-shadow"
                    >
                      {/* Part Header */}
                      <div className="bg-gradient-to-r from-gray-50 to-gray-100 px-4 py-2 border-b border-gray-200 flex items-center justify-between">
                        <h4 className="font-semibold text-gray-800">
                          Part {part.index} of {parts.length}
                        </h4>
                        {selectedPartIndex === null && (
                          <button
                            onClick={() => setSelectedPartIndex(idx)}
                            className="text-xs text-blue-600 hover:text-blue-700 font-medium"
                          >
                            Expand
                          </button>
                        )}
                      </div>

                      {/* Part Content */}
                      <div className="grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-gray-200">
                        {/* Original */}
                        <div className="p-4 bg-white">
                          <div className="flex items-center justify-between mb-2">
                            <h5 className="text-sm font-semibold text-gray-700 flex items-center">
                              <svg className="w-4 h-4 mr-1.5 text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                              </svg>
                              Original
                              {part.detected_language ? (
                                <span className="ml-2 px-2 py-0.5 bg-green-100 text-green-700 text-xs font-medium rounded">
                                  {part.detected_language.toUpperCase()} {part.language_confidence ? `(${(part.language_confidence * 100).toFixed(0)}%)` : ''}
                                </span>
                              ) : (
                                <span className="ml-2 text-xs text-gray-500">({data.source_language || '🌍 Auto-detect'})</span>
                              )}
                            </h5>
                            <span className="text-xs text-gray-500">
                              {part.original.length} chars
                            </span>
                          </div>
                          <div className="prose prose-sm max-w-none">
                            <p className="text-gray-700 whitespace-pre-wrap leading-relaxed text-sm">
                              {part.original}
                            </p>
                          </div>
                        </div>

                        {/* Translated */}
                        <div className="p-4 bg-gradient-to-br from-blue-50/30 to-indigo-50/30">
                          <div className="flex items-center justify-between mb-2">
                            <h5 className="text-sm font-semibold text-blue-800 flex items-center">
                              <svg className="w-4 h-4 mr-1.5 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 5h12M9 3v2m1.048 9.5A18.022 18.022 0 016.412 9m6.088 9h7M11 21l5-10 5 10M12.751 5C11.783 10.77 8.07 15.61 3 18.129" />
                              </svg>
                              Translated ({data.target_language})
                            </h5>
                            <span className="text-xs text-blue-600">
                              {part.translated.length} chars
                            </span>
                          </div>
                          <div className="prose prose-sm max-w-none">
                            <p className="text-gray-700 whitespace-pre-wrap leading-relaxed text-sm">
                              {part.translated || (
                                <span className="text-gray-400 italic">No translation available</span>
                              )}
                            </p>
                          </div>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {data && viewMode === 'full' && (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Original */}
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-lg font-semibold text-gray-800 flex items-center">
                      <svg className="w-5 h-5 mr-2 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                      </svg>
                      Original ({data.source_language || '🌍 Auto-detect'})
                    </h3>
                    <span className="text-xs text-gray-500">
                      {data.original_text.length} characters
                    </span>
                  </div>
                  <div className="bg-gray-50 rounded-lg p-4 border border-gray-200 max-h-[60vh] overflow-y-auto">
                    <div className="prose prose-sm max-w-none whitespace-pre-wrap text-gray-700 leading-relaxed">
                      {data.original_text}
                    </div>
                  </div>
                </div>

                {/* Translated */}
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-lg font-semibold text-blue-800 flex items-center">
                      <svg className="w-5 h-5 mr-2 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 5h12M9 3v2m1.048 9.5A18.022 18.022 0 016.412 9m6.088 9h7M11 21l5-10 5 10M12.751 5C11.783 10.77 8.07 15.61 3 18.129" />
                      </svg>
                      Translated ({data.target_language})
                    </h3>
                    <span className="text-xs text-blue-600">
                      {data.translated_text.length} characters
                    </span>
                  </div>
                  <div className="bg-gradient-to-br from-blue-50 to-indigo-50 rounded-lg p-4 border border-blue-200 max-h-[60vh] overflow-y-auto">
                    <div className="prose prose-sm max-w-none whitespace-pre-wrap text-gray-700 leading-relaxed">
                      {data.translated_text}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Footer */}
          <div className="flex items-center justify-between gap-3 p-6 border-t bg-gray-50">
            {/* Show regenerate button if segments modified */}
            {data && segments.length > 0 && modifiedSegmentsCount > 0 ? (
              <div className="flex items-center gap-3 flex-1">
                <div className="flex items-center gap-2 text-sm text-gray-600">
                  <svg className="w-5 h-5 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <span className="font-medium">{modifiedSegmentsCount} {modifiedSegmentsCount === 1 ? 'segment' : 'segments'} modified</span>
                </div>
                <RegenerateFileButton
                  jobId={jobId}
                  modifiedCount={modifiedSegmentsCount}
                  onRegenerateSuccess={handleRegenerateSuccess}
                />
              </div>
            ) : (
              <div></div>
            )}

            <button
              onClick={onClose}
              className="px-6 py-2.5 text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors font-medium"
            >
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
