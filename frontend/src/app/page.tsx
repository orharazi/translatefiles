'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import FileUploader from '@/components/FileUploader';
import LanguageSelector from '@/components/LanguageSelector';
import { useFileUpload } from '@/hooks/useFileUpload';
import { Language } from '@/types';

export default function Home() {
  const router = useRouter();
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [sourceLanguage, setSourceLanguage] = useState<Language | null>(null);
  const [targetLanguage, setTargetLanguage] = useState<Language | null>({ code: 'he', name: 'Hebrew', flag: '🇮🇱' });
  const [uploadError, setUploadError] = useState<string | null>(null);

  const { uploadFile, isLoading } = useFileUpload();

  const handleFileSelect = (file: File) => {
    setSelectedFile(file);
    setUploadError(null);
  };

  const handleUpload = async () => {
    if (!selectedFile || !targetLanguage) {
      setUploadError('Please select a file and target language');
      return;
    }

    if (sourceLanguage && sourceLanguage.code === targetLanguage.code) {
      setUploadError('Source and target languages must be different');
      return;
    }

    setUploadError(null);

    try {
      const result = await uploadFile(
        selectedFile,
        sourceLanguage?.code || null,
        targetLanguage.code
      );

      if (result.success && result.data?.job_id) {
        // Redirect to the translation progress page
        router.push(`/translate/${result.data.job_id}`);
      } else {
        setUploadError(result.error?.message || 'Upload failed');
      }
    } catch (error) {
      setUploadError(
        error instanceof Error ? error.message : 'An unexpected error occurred'
      );
    }
  };

  return (
    <main className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100">
      <div className="container mx-auto px-4 py-8 max-w-4xl">
        {/* Header */}
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-gray-900 mb-2">
            File Translation System
          </h1>
          <p className="text-lg text-gray-600">
            AI-powered translation for documents and audio files
          </p>
        </div>

        {/* Main Card */}
        <div className="bg-white rounded-lg shadow-xl p-8">
          {/* Upload Section */}
          <div className="mb-6">
            <h2 className="text-xl font-semibold text-gray-800 mb-4">
              1. Select File
            </h2>
            <FileUploader
              onFileSelect={handleFileSelect}
              selectedFile={selectedFile}
            />
          </div>

          {/* Language Selection */}
          <div className="mb-6">
            <h2 className="text-xl font-semibold text-gray-800 mb-4">
              2. Choose Languages
            </h2>
            <div className="grid md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Source Language <span className="text-gray-500 font-normal">(Optional - Auto-detect)</span>
                </label>
                <LanguageSelector
                  value={sourceLanguage}
                  onChange={setSourceLanguage}
                  placeholder="🌍 Auto-detect language"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Target Language
                </label>
                <LanguageSelector
                  value={targetLanguage}
                  onChange={setTargetLanguage}
                  placeholder="Select target language"
                />
              </div>
            </div>
          </div>

          {/* Error Display */}
          {uploadError && (
            <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg">
              <p className="text-red-800 text-sm">{uploadError}</p>
            </div>
          )}

          {/* Upload Button */}
          <div className="mb-6">
            <h2 className="text-xl font-semibold text-gray-800 mb-4">
              3. Start Translation
            </h2>
            <button
              onClick={handleUpload}
              disabled={
                !selectedFile || !targetLanguage || isLoading
              }
              className={`w-full py-3 px-6 rounded-lg font-semibold text-white transition-all ${
                !selectedFile || !targetLanguage || isLoading
                  ? 'bg-gray-400 cursor-not-allowed'
                  : 'bg-blue-600 hover:bg-blue-700 active:scale-95'
              }`}
            >
              {isLoading ? (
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
                  Uploading...
                </span>
              ) : (
                'Translate File'
              )}
            </button>
          </div>

          {/* File Info */}
          <div className="text-sm text-gray-500 space-y-1">
            <p>Supported formats: PPTX, PDF, DOCX, MP3, WAV, M4A</p>
            <p>Maximum file size: 100MB (documents), 500MB (audio)</p>
            <p>50+ languages supported</p>
          </div>
        </div>

        {/* Footer */}
        <div className="text-center mt-8 text-sm text-gray-600">
          <p>Powered by OpenAI GPT-4o, Whisper, and ElevenLabs</p>
        </div>
      </div>
    </main>
  );
}
