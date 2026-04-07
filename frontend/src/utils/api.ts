// API client for the Narrative Ledger backend

import type { ClaimAnalysisRequest, ClaimAnalysisResponse, AnalysisState } from '../types';

const API_BASE = '/api';

export async function submitAnalysis(request: ClaimAnalysisRequest): Promise<ClaimAnalysisResponse> {
  const response = await fetch(`${API_BASE}/analyze`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || 'Failed to submit analysis');
  }

  return response.json();
}

export async function getAnalysis(analysisId: string): Promise<AnalysisState> {
  const response = await fetch(`${API_BASE}/analysis/${analysisId}`);

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || 'Failed to get analysis');
  }

  return response.json();
}

export async function getAnalysisProgress(analysisId: string): Promise<AnalysisState['progress']> {
  const response = await fetch(`${API_BASE}/analysis/${analysisId}/progress`);

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || 'Failed to get progress');
  }

  return response.json();
}

export async function downloadBundle(bundleId: string): Promise<Blob> {
  const response = await fetch(`${API_BASE}/bundle/${bundleId}/download`);

  if (!response.ok) {
    throw new Error('Failed to download bundle');
  }

  return response.blob();
}

// Polling helper for analysis progress
export function pollAnalysis(
  analysisId: string,
  onUpdate: (state: AnalysisState) => void,
  intervalMs: number = 2000
): () => void {
  let cancelled = false;

  const poll = async () => {
    if (cancelled) return;

    try {
      const state = await getAnalysis(analysisId);
      onUpdate(state);

      if (state.status !== 'complete' && state.status !== 'failed') {
        setTimeout(poll, intervalMs);
      }
    } catch (error) {
      console.error('Polling error:', error);
      if (!cancelled) {
        setTimeout(poll, intervalMs * 2); // Back off on error
      }
    }
  };

  poll();

  return () => {
    cancelled = true;
  };
}
