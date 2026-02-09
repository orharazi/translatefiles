'use client';

import { useSegmentTranslations } from '@/hooks/useSegmentTranslations';
import { useEffect, useRef } from 'react';

interface LiveTranslationViewerProps {
  jobId: string;
}

export default function LiveTranslationViewer({ jobId }: LiveTranslationViewerProps) {
  const { segments, latestSegment, isConnected, getLastSegments } = useSegmentTranslations(jobId);
  const containerRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to latest translation
  useEffect(() => {
    if (containerRef.current && latestSegment) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
    }
  }, [latestSegment]);

  // Get last 3 segments for display
  const displaySegments = getLastSegments(3);

  // Debug logging
  console.log('🔍 LiveTranslationViewer Debug:', {
    jobId,
    totalSegments: segments.length,
    displaySegmentsCount: displaySegments.length,
    isConnected,
    latestSegment: latestSegment ? 'exists' : 'null',
    displaySegments: displaySegments.map(s => ({
      id: s.segment_id,
      index: s.segment_index,
      hasOriginal: !!s.original_text,
      hasTranslated: !!s.translated_text
    }))
  });

  if (displaySegments.length === 0) {
    console.log('⚠️ No segments to display - showing waiting message');
    return (
      <div className="text-center text-gray-500 py-12">
        <div className="inline-flex items-center space-x-2">
          <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-blue-600"></div>
          <span>Waiting for translation to begin... (Total segments: {segments.length})</span>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Connection Status */}
      <div className="flex items-center justify-between text-sm">
        <div className="flex items-center space-x-2">
          <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-500' : 'bg-red-500'}`}></div>
          <span className="text-gray-600">
            {isConnected ? 'Live Translation Feed' : 'Reconnecting...'}
          </span>
        </div>
        {latestSegment && (
          <span className="text-gray-600">
            {latestSegment.segment_index + 1} / {latestSegment.total_segments} segments
          </span>
        )}
      </div>

      {/* Scrollable Segment Feed - Show Last 3 */}
      <div
        ref={containerRef}
        className="space-y-3 max-h-[600px] overflow-y-auto pr-2 scrollbar-thin scrollbar-thumb-blue-300 scrollbar-track-gray-100"
      >
        {displaySegments.map((segment, index) => (
          <div
            key={segment.segment_id}
            className="bg-white rounded-lg shadow-md border border-gray-200 overflow-hidden animate-fadeIn"
          >
            {/* Segment Header */}
            <div className="bg-gradient-to-r from-blue-50 to-indigo-50 px-4 py-2 border-b border-blue-200">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-blue-800">
                  Segment {segment.segment_index + 1}
                </span>
                <div className="flex items-center space-x-2">
                  <span className="text-xs text-gray-600 font-mono">
                    {segment.detected_language.toUpperCase()}
                  </span>
                  {index === displaySegments.length - 1 && (
                    <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-green-500 text-white animate-pulse">
                      Latest
                    </span>
                  )}
                </div>
              </div>
            </div>

            {/* Side-by-side Translation */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-0">
              {/* Original Text */}
              <div className="p-4 border-r border-gray-200">
                <div className="text-xs font-semibold text-gray-500 mb-2 flex items-center">
                  <svg className="w-3 h-3 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                  </svg>
                  Original
                </div>
                <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-wrap">
                  {segment.original_text || "Processing..."}
                </p>
              </div>

              {/* Translated Text */}
              <div className="p-4 bg-gradient-to-br from-white to-blue-50/20">
                <div className="text-xs font-semibold text-blue-600 mb-2 flex items-center">
                  <svg className="w-3 h-3 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 5h12M9 3v2m1.048 9.5A18.022 18.022 0 016.412 9m6.088 9h7M11 21l5-10 5 10M12.751 5C11.783 10.77 8.07 15.61 3 18.129" />
                  </svg>
                  Translated
                </div>
                <p className="text-sm text-gray-800 leading-relaxed whitespace-pre-wrap font-medium">
                  {segment.translated_text || "Translating..."}
                </p>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Summary Info */}
      <div className="flex items-center justify-between text-xs text-gray-500 bg-gray-50 rounded-lg px-4 py-2">
        <span>
          {segments.length > 3 ? (
            <>
              Showing last 3 of <span className="font-semibold text-gray-700">{segments.length}</span> segments
            </>
          ) : (
            <>
              <span className="font-semibold text-gray-700">{segments.length}</span> segment{segments.length !== 1 ? 's' : ''} translated
            </>
          )}
        </span>
        {latestSegment && (
          <span className="text-blue-600 font-medium">
            {Math.round(latestSegment.progress)}% complete
          </span>
        )}
      </div>
    </div>
  );
}
