import { useEffect, useState, useRef } from 'react';
import { io, Socket } from 'socket.io-client';
import { ProgressUpdate, JobStatus } from '@/types';
import { WS_BASE_URL, API_BASE_URL } from '@/utils/constants';

export const useProgress = (jobId: string) => {
  const [progress, setProgress] = useState(0);
  const [stage, setStage] = useState<string | null>(null);
  const [status, setStatus] = useState<JobStatus>('pending');
  const [isConnected, setIsConnected] = useState(false);
  const [hasReceivedUpdate, setHasReceivedUpdate] = useState(false);
  const socketRef = useRef<Socket | null>(null);

  useEffect(() => {
    if (!jobId) return;

    // Reset staleness tracking when jobId changes
    setHasReceivedUpdate(false);

    // Create socket connection
    const socket = io(WS_BASE_URL, {
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionAttempts: 5,
      reconnectionDelay: 1000,
    });

    socketRef.current = socket;

    // Connection handlers
    socket.on('connect', async () => {
      console.log('WebSocket connected');
      setIsConnected(true);

      // Fetch initial job state (critical for jobs that completed before page load)
      try {
        console.log('🔄 Fetching initial job state for:', jobId);
        const response = await fetch(`${API_BASE_URL}/api/v1/jobs/${jobId}`);

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }

        const jobData = await response.json();

        // Backend returns job object directly (not wrapped in {success, data})
        if (jobData && jobData.id) {
          console.log('✅ Initial job state:', {
            status: jobData.status,
            progress: jobData.progress,
            stage: 'N/A (from polling)'
          });

          // Initialize with current state from API
          setProgress(jobData.progress || 0);
          setStatus(jobData.status || 'pending');
          // Note: We don't set stage from polling, only from WebSocket events

          // Mark as having initial data (not stale)
          setHasReceivedUpdate(true);
        }
      } catch (error) {
        console.error('❌ Failed to fetch initial job state:', error);
        // Continue anyway - WebSocket events will provide updates
      }

      // Subscribe to job updates
      socket.emit('subscribe_job', { job_id: jobId });
    });

    socket.on('disconnect', () => {
      console.log('WebSocket disconnected');
      setIsConnected(false);
    });

    socket.on('connect_error', (error) => {
      console.error('WebSocket connection error:', error);
      setIsConnected(false);
    });

    // Progress update handler
    socket.on('job_progress', (data: ProgressUpdate) => {
      console.log('📊 Progress update received:', data);
      if (data.job_id === jobId) {
        // Log stage changes
        const oldStage = stage;
        const newStage = data.stage || null;
        if (oldStage && newStage && oldStage !== newStage) {
          console.log(`🎯 Stage transition: ${oldStage} → ${newStage}`);
        }

        setProgress(data.progress);
        setStage(newStage);
        setStatus(data.status || 'processing');  // Default to processing if not provided
        setHasReceivedUpdate(true);  // Mark as having received updates
        console.log(`✅ Progress updated: ${data.progress}% - Stage: ${data.stage || 'none'} - Status: ${data.status || 'processing'}`);
      }
    });

    // Job status update handler
    socket.on('job_status', (data: ProgressUpdate) => {
      console.log('📋 Status update received:', data);
      if (data.job_id === jobId) {
        setStatus(data.status);
        setProgress(data.progress);
        if (data.stage) {
          setStage(data.stage);
        }
        setHasReceivedUpdate(true);  // Mark as having received updates
        console.log(`✅ Status updated: ${data.status} - ${data.progress}%`);
      }
    });

    // Cleanup on unmount
    return () => {
      if (socketRef.current) {
        socketRef.current.emit('unsubscribe_job', { job_id: jobId });
        socketRef.current.disconnect();
      }
    };
  }, [jobId]);

  return {
    progress,
    stage,
    status,
    isConnected,
    hasReceivedUpdate,
  };
};
