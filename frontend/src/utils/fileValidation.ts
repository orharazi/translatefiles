import {
  SUPPORTED_FILE_TYPES,
  MAX_FILE_SIZE_DOCUMENT,
  MAX_FILE_SIZE_AUDIO,
} from './constants';
import { FileValidation } from '@/types';

export const validateFile = (file: File): FileValidation => {
  // Get file extension
  const extension = '.' + file.name.split('.').pop()?.toLowerCase();

  // Check if file type is supported
  if (!SUPPORTED_FILE_TYPES.includes(extension)) {
    return {
      isValid: false,
      error: `File type not supported. Supported types: ${SUPPORTED_FILE_TYPES.join(', ')}`,
    };
  }

  // Check file size based on type
  const isAudioFile = ['.mp3', '.wav', '.m4a'].includes(extension);
  const maxSize = isAudioFile ? MAX_FILE_SIZE_AUDIO : MAX_FILE_SIZE_DOCUMENT;

  if (file.size > maxSize) {
    const maxSizeMB = maxSize / (1024 * 1024);
    return {
      isValid: false,
      error: `File size exceeds maximum limit of ${maxSizeMB}MB for ${
        isAudioFile ? 'audio' : 'document'
      } files`,
    };
  }

  // Check if file size is 0
  if (file.size === 0) {
    return {
      isValid: false,
      error: 'File is empty',
    };
  }

  return { isValid: true };
};

export const getFileExtension = (fileName: string): string => {
  return '.' + fileName.split('.').pop()?.toLowerCase();
};

export const isAudioFile = (fileName: string): boolean => {
  const extension = getFileExtension(fileName);
  return ['.mp3', '.wav', '.m4a'].includes(extension);
};

export const isDocumentFile = (fileName: string): boolean => {
  const extension = getFileExtension(fileName);
  return ['.pptx', '.pdf', '.docx'].includes(extension);
};
