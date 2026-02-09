'use client';

import { useEffect, useState } from 'react';
import { io, Socket } from 'socket.io-client';
import { TranslationChunk } from '@/types';

const WS_BASE_URL = process.env.NEXT_PUBLIC_WS_URL || 'http://localhost:8000';

export const useTranslationChunks = (jobId: string) => {
  const [chunks, setChunks] = useState<TranslationChunk[]>([]);
  const [currentChunk, setCurrentChunk] = useState<TranslationChunk | null>(null);
  const [isConnected, setIsConnected] = useState(false);

  useEffect(() => {
    if (!jobId) return;

    console.log('🔌 Connecting to WebSocket for translation chunks...', jobId);

    const socket: Socket = io(WS_BASE_URL, {
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 5000,
      reconnectionAttempts: 5,
    });

    socket.on('connect', () => {
      console.log('✅ WebSocket connected for chunks');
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

    // Listen for translation chunks
    socket.on('translation_chunk', (data: TranslationChunk) => {
      console.log('📝 Translation chunk received:', data);

      if (data.job_id === jobId) {
        setCurrentChunk(data);

        setChunks((prev) => {
          // Update existing chunk or append new one
          const existingIndex = prev.findIndex(
            (c) => c.chunk_index === data.chunk_index
          );

          if (existingIndex >= 0) {
            const updated = [...prev];
            updated[existingIndex] = data;
            return updated;
          }

          // Add new chunk and sort by index
          return [...prev, data].sort((a, b) => a.chunk_index - b.chunk_index);
        });
      }
    });

    return () => {
      console.log('🔌 Disconnecting WebSocket for chunks');
      socket.emit('unsubscribe_job', { job_id: jobId });
      socket.disconnect();
    };
  }, [jobId]);

  return {
    chunks,
    currentChunk,
    isConnected,
  };
};
