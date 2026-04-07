// API Types for the Narrative Ledger

export type Verdict = 'TRUE' | 'FALSE' | 'PARTIALLY_TRUE' | 'UNVERIFIABLE';
export type ConsensusType = 'strong' | 'weak' | 'none';
export type AnalysisStatus = 'pending' | 'decomposing' | 'gathering_evidence' | 'verifying' | 'analyzing' | 'synthesizing' | 'complete' | 'failed';
export type AnalysisMode = 'quick_check' | 'verified' | 'deep_analysis';

export interface ClaimAnalysisRequest {
  claim: string;
  models: string[];
  agents: string[];
  mode: AnalysisMode;
  clarifications?: Record<string, string>; // Answers to ambiguity questions
  settings?: {
    evidence_quality_threshold: string;
    cross_reference_minimum: number;
    temporal_range: string;
    include_partisan_sources: boolean;
    assume_typical_if_ambiguous: boolean;
    show_alternative_interpretations: boolean;
  };
}

export interface ClaimAnalysisResponse {
  analysis_id: string;
  status: AnalysisStatus;
  estimated_time: number;
  websocket_url?: string;
}

export interface AnalysisProgress {
  stage: string;
  overall: number;
  details: string;
  timestamp?: string;
}

export interface EvidenceCitation {
  evidence_id: string;
  description: string;
  weight: 'primary' | 'supporting' | 'contextual';
}

export interface ModelOpinion {
  model: string;
  verdict: Verdict;
  confidence: number;
  key_points: string[];
}

export interface ExecutiveSummary {
  verdict: Verdict;
  confidence: number;
  consensus_type: ConsensusType;
  evidence_quality: string;
  summary: string;
}

export interface EvidenceSummary {
  total_evidence_pieces: number;
  primary_sources: number;
  secondary_sources: number;
  tertiary_sources: number;
  quality_grade: string;
  strongest_evidence: Array<{
    evidence_id: string;
    citations?: number;
    type?: string;
  }>;
}

export interface AnalysisResult {
  claim_id: string;
  original_claim: string;
  analysis_timestamp: string;
  executive_summary: ExecutiveSummary;
  model_opinions: ModelOpinion[];
  evidence_summary: EvidenceSummary;
  caveats_and_context: string[];
  full_model_analyses?: Array<{
    model: string;
    verdict: Verdict;
    confidence: number;
    analysis: string;
    caveats?: string;
    areas_of_disagreement?: string;
    key_supporting_evidence: EvidenceCitation[];
    key_contradicting_evidence: EvidenceCitation[];
  }>;
  disagreements: Array<{
    type: string;
    minority_verdict: string;
    models: string[];
    reasoning?: string;
  }>;
  selected_interpretation?: Record<string, string>;
  uncertainty_disclosure?: {
    confidence_statement: string;
    assumptions: string[];
    unavailable_evidence: string[];
    change_conditions: string[];
  };
  source_quality_breakdown?: Record<string, number>;
  evidence_provenance?: Array<{
    source: string;
    label: string;
    count: number;
    source_url?: string;
  }>;
  evidence_catalog?: Array<{
    evidence_id: string;
    agent_type: string;
    source: string;
    source_url: string;
    claim: string;
    evidence_type: string;
    credibility_score?: number;
    verification_status?: string;
    cross_reference_count?: number;
  }>;
  alternative_interpretations?: Array<{
    dimension: string;
    question: string;
    selected: string;
    alternatives: string[];
    potential_impact: string;
  }>;
  chain_integrity?: {
    events_count: number;
    final_chain_hash: string;
    hash_chain_valid: boolean;
  };
  trace_events?: Array<{
    stage: string;
    details: string;
    payload_hash: string;
    previous_chain_hash: string;
    chain_hash: string;
    timestamp: string;
  }>;
  reproducibility_hash: string;
  evidence_bundle_available: boolean;
  bundle_url?: string;
  bundle_id?: string;
}

export interface Ambiguity {
  type: 'temporal' | 'scope' | 'entity' | 'metric';
  question: string;
  options: string[];
}

export interface ClarificationNeeded {
  needs_clarification: boolean;
  ambiguities: Ambiguity[];
  typical_interpretation?: Record<string, string>;
}

export interface AnalysisState {
  analysis_id: string;
  status: AnalysisStatus;
  progress: AnalysisProgress;
  result?: AnalysisResult | ClarificationNeeded;
  error?: string;
}

// Available models
export const AVAILABLE_MODELS = [
  // Free models (recommended)
  { id: 'groq-llama-3.3-70b', name: 'Llama 3.3 70B (Groq)', provider: 'Groq', free: true },
  { id: 'gemini-1.5-pro', name: 'Gemini 1.5 Pro', provider: 'Google', free: true },
  { id: 'ollama-llama3.2', name: 'Llama 3.2 (Local)', provider: 'Ollama', free: true },
  // Paid models
  { id: 'claude-sonnet-4-5', name: 'Claude Sonnet 4.5', provider: 'Anthropic', free: false },
  { id: 'claude-opus-4-1', name: 'Claude Opus 4.1', provider: 'Anthropic', free: false },
  { id: 'gpt-4o', name: 'GPT-4o', provider: 'OpenAI', free: false },
  { id: 'gpt-4-turbo', name: 'GPT-4 Turbo', provider: 'OpenAI', free: false },
];

// Available agents
export const AVAILABLE_AGENTS = [
  { id: 'legislative', name: 'Legislative Records', description: 'Voting records, bill sponsorship, committee actions' },
  { id: 'media', name: 'Media Analysis', description: 'News coverage, fact-checks, reporting' },
  { id: 'social_media', name: 'Social Media', description: 'Official statements, tweets, posts' },
  { id: 'video_audio', name: 'Video/Audio', description: 'Speeches, interviews, debates' },
  { id: 'economic_data', name: 'Economic Data', description: 'Statistics, budget data' },
  { id: 'academic', name: 'Academic Research', description: 'Research papers, policy studies' },
];
