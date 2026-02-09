'use client';

import { useEffect, useState, useRef } from 'react';
import { io, Socket } from 'socket.io-client';
import { SegmentTranslation } from '@/types';

const WS_BASE_URL = process.env.NEXT_PUBLIC_WS_URL || 'http://localhost:8000';
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export const useSegmentTranslations = (jobId: string) => {
  const [segments, setSegments] = useState<SegmentTranslation[]>([]);
  const [latestSegment, setLatestSegment] = useState<SegmentTranslation | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const socketRef = useRef<Socket | null>(null);

  // Load existing segments when component mounts (with polling for active translation)
  useEffect(() => {
    if (!jobId) return;

    let pollCount = 0;
    const maxPolls = 10; // Poll up to 10 times (20 seconds)

    const loadExistingSegments = async () => {
      try {
        console.log('📥 Loading existing segments for job:', jobId, `(attempt ${pollCount + 1})`);
        const response = await fetch(`${API_BASE_URL}/api/v1/jobs/${jobId}/segments`);
        const data = await response.json();

        if (data.success && data.segments && data.segments.length > 0) {
          console.log(`✅ Loaded ${data.segments.length} existing segments`);
          setSegments(data.segments);
          setLatestSegment(data.segments[data.segments.length - 1]);
        } else {
          // No segments yet - retry if translation might be starting
          pollCount++;
          if (pollCount < maxPolls) {
            console.log('⏳ No segments yet, retrying in 2s...');
            setTimeout(loadExistingSegments, 2000);
          } else {
            console.log('⏹️ Stopped polling - waiting for WebSocket updates');
          }
        }
      } catch (error) {
        console.error('❌ Failed to load existing segments:', error);
      }
    };

    loadExistingSegments();
  }, [jobId]);

  useEffect(() => {
    if (!jobId) return;

    console.log('🔌 Connecting to WebSocket for segment translations...', jobId);

    const socket: Socket = io(WS_BASE_URL, {
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 5000,
      reconnectionAttempts: 5,
    });

    socketRef.current = socket;

    socket.on('connect', () => {
      console.log('✅ WebSocket connected for segment translations');
      setIsConnected(true);
      // Subscribe to job updates
      socket.emit('subscribe_job', { job_id: jobId });
    });

    socket.on('disconnect', () => {
      console.log('❌ WebSocket disconnected');
      setIsConnected(false);
    });

    socket.on('connect_error', (error) => {
      console.error('❌ WebSocket connection error:', error);
      setIsConnected(false);
    });

    // Listen for segment translations
    socket.on('segment_translation', (data: SegmentTranslation) => {
      console.log('📝 Segment translation received:', data);

      if (data.job_id === jobId) {
        setLatestSegment(data);

        setSegments((prev) => {
          // Check if segment already exists (update) or add new
          const existingIndex = prev.findIndex(
            (s) => s.segment_id === data.segment_id
          );

          if (existingIndex >= 0) {
            // Update existing segment
            const updated = [...prev];
            updated[existingIndex] = data;
            return updated;
          }

          // Add new segment (maintain chronological order)
          return [...prev, data];
        });
      }
    });

    return () => {
      console.log('🔌 Disconnecting WebSocket for segment translations');
      if (socketRef.current) {
        socketRef.current.emit('unsubscribe_job', { job_id: jobId });
        socketRef.current.disconnect();
      }
    };
  }, [jobId]);

  // Get last N segments for display
  const getLastSegments = (count: number = 3): SegmentTranslation[] => {
    return segments.slice(-count);
  };

  return {
    segments,
    latestSegment,
    isConnected,
    getLastSegments,
  };
};
