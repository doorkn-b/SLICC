// Custom hook for managing analysis state

import { useState, useCallback, useEffect } from 'react';
import { useMutation } from '@tanstack/react-query';
import { submitAnalysis, pollAnalysis } from '../utils/api';
import type { ClaimAnalysisRequest, AnalysisState, AnalysisStatus } from '../types';

interface UseAnalysisReturn {
  // State
  analysisId: string | null;
  status: AnalysisStatus | null;
  progress: number;
  progressDetails: string;
  result: AnalysisState['result'] | null;
  error: string | null;
  isLoading: boolean;

  // Actions
  analyze: (request: ClaimAnalysisRequest) => void;
  reset: () => void;
}

export function useAnalysis(): UseAnalysisReturn {
  const [analysisId, setAnalysisId] = useState<string | null>(null);
  const [status, setStatus] = useState<AnalysisStatus | null>(null);
  const [progress, setProgress] = useState(0);
  const [progressDetails, setProgressDetails] = useState('');
  const [result, setResult] = useState<AnalysisState['result'] | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Mutation for submitting analysis
  const mutation = useMutation({
    mutationFn: submitAnalysis,
    onSuccess: (data) => {
      setAnalysisId(data.analysis_id);
      setStatus(data.status);
      setProgress(0);
      setProgressDetails('Starting analysis...');
    },
    onError: (err: Error) => {
      setError(err.message);
      setStatus('failed');
    },
  });

  // Poll for updates when we have an analysis ID
  useEffect(() => {
    if (!analysisId || status === 'complete' || status === 'failed') {
      return;
    }

    const cancel = pollAnalysis(analysisId, (state) => {
      setStatus(state.status);
      setProgress(state.progress?.overall ?? 0);
      setProgressDetails(state.progress?.details ?? '');

      if (state.result) {
        setResult(state.result);
      }

      if (state.error) {
        setError(state.error);
      }
    });

    return cancel;
  }, [analysisId, status]);

  const analyze = useCallback((request: ClaimAnalysisRequest) => {
    // Reset state
    setAnalysisId(null);
    setStatus(null);
    setProgress(0);
    setProgressDetails('');
    setResult(null);
    setError(null);

    mutation.mutate(request);
  }, [mutation]);

  const reset = useCallback(() => {
    setAnalysisId(null);
    setStatus(null);
    setProgress(0);
    setProgressDetails('');
    setResult(null);
    setError(null);
  }, []);

  return {
    analysisId,
    status,
    progress,
    progressDetails,
    result,
    error,
    isLoading: mutation.isPending || (status !== null && status !== 'complete' && status !== 'failed'),
    analyze,
    reset,
  };
}
