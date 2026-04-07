// Main App component

import { useState } from 'react';
import { InputBox } from './components/InputBox';
import { ModelSelector } from './components/ModelSelector';
import { ProgressView } from './components/ProgressView';
import { ResultsDisplay } from './components/ResultsDisplay';
import { ClarificationDialog } from './components/ClarificationDialog';
import { useAnalysis } from './hooks/useAnalysis';
import { downloadBundle } from './utils/api';
import type { AnalysisMode, AnalysisResult, ClarificationNeeded } from './types';

function App() {
  const [currentClaim, setCurrentClaim] = useState('');
  const [selectedModels, setSelectedModels] = useState(['groq-llama-3.3-70b', 'gemini-1.5-pro']);
  const [selectedAgents, setSelectedAgents] = useState(['auto']);
  const [analysisMode, setAnalysisMode] = useState<AnalysisMode>('verified');
  const [showSettings, setShowSettings] = useState(false);

  const {
    status,
    progress,
    progressDetails,
    result,
    error,
    isLoading,
    analyze,
    reset,
  } = useAnalysis();

  const handleSubmit = (
    claim: string,
    clarifications?: Record<string, string>,
    assumeTypicalIfAmbiguous: boolean = false
  ) => {
    setCurrentClaim(claim);
    analyze({
      claim,
      models: selectedModels,
      agents: selectedAgents,
      mode: analysisMode,
      clarifications,
      settings: {
        evidence_quality_threshold: 'high',
        cross_reference_minimum: 2,
        temporal_range: 'all_time',
        include_partisan_sources: true,
        assume_typical_if_ambiguous: assumeTypicalIfAmbiguous || analysisMode === 'quick_check',
        show_alternative_interpretations: analysisMode !== 'quick_check',
      },
    });
  };

  const handleClarificationSubmit = (clarifications: Record<string, string>) => {
    handleSubmit(currentClaim, clarifications);
  };

  const handleUseTypicalInterpretation = (clarifications: Record<string, string>) => {
    handleSubmit(currentClaim, clarifications, true);
  };

  const handleNewAnalysis = () => {
    setCurrentClaim('');
    reset();
  };

  const handleDownloadBundle = async (bundleId: string) => {
    try {
      const blob = await downloadBundle(bundleId);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${bundleId}.zip`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Bundle download failed', err);
    }
  };

  // Check if result needs clarification
  const needsClarification = result && 'needs_clarification' in result && result.needs_clarification;
  const clarificationData = needsClarification ? result as ClarificationNeeded : null;

  // Determine what to show
  const showInput = !isLoading && !result;
  const showProgress = isLoading && status && status !== 'complete' && status !== 'failed' && !needsClarification;
  const showResults = result && status === 'complete' && !needsClarification;
  const showError = error && status === 'failed';

  return (
    <div className="min-h-screen text-zinc-100">
      {/* Header */}
      <header className="sticky top-0 z-50 shadow-lg" style={{ backgroundColor: '#1a1a1d' }}>
        <div className="max-w-6xl mx-auto px-6 py-5 flex items-center justify-between">
          <div className="flex items-center gap-4">
            {/* Logo/Icon */}
            <div className="w-10 h-10 rounded-xl bg-green-600 flex items-center justify-center shadow-lg shadow-green-500/20">
              <svg className="w-6 h-6 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            </div>
            <div>
              <h1 className="text-2xl font-display tracking-tight text-white">
                The Narrative Ledger
              </h1>
              <p className="text-sm text-zinc-400 font-light">
                Multi-perspective political fact-checking
              </p>
            </div>
          </div>
          <nav className="flex items-center gap-6">
            <a href="#" className="text-sm text-zinc-400 hover:text-white transition-colors font-medium">
              About
            </a>
            <a href="#" className="text-sm text-zinc-400 hover:text-white transition-colors font-medium">
              Methodology
            </a>
            <div className="w-px h-5 bg-zinc-700" />
            <a href="#" className="btn-secondary text-sm">
              Sign In
            </a>
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-6xl mx-auto px-6 py-12">
        {showInput && (
          <div className="space-y-10 animate-fade-in-up">
            {/* Hero Section */}
            <div className="text-center max-w-3xl mx-auto space-y-6">
              {/* Decorative element */}
              <div className="flex items-center justify-center gap-3 mb-8">
                <div className="decorative-line w-16" />
                <span className="text-green-500 text-sm font-medium uppercase tracking-widest">
                  Verify Truth
                </span>
                <div className="decorative-line w-16" />
              </div>

              <div className="pb-4">
                <h2 className="text-4xl md:text-5xl font-display text-white leading-tight">
                  Verify Political Claims
                </h2>
                <p className="text-4xl md:text-5xl font-display mt-3 gradient-text inline-block">
                  With Transparency
                </p>
              </div>

              <p className="text-lg text-zinc-400 font-light max-w-2xl mx-auto leading-relaxed">
                Enter a political claim below and our AI council will analyze it using
                multiple models and evidence sources to provide transparent, verifiable fact-checking.
              </p>
            </div>

            {/* Input Card */}
            <div className="card-elevated p-8 glow-hover">
              <div className="mb-5 flex flex-wrap gap-2">
                {[
                  { id: 'quick_check', label: 'Quick Check' },
                  { id: 'verified', label: 'Verified Check' },
                  { id: 'deep_analysis', label: 'Deep Analysis' },
                ].map((option) => (
                  <button
                    key={option.id}
                    onClick={() => setAnalysisMode(option.id as AnalysisMode)}
                    className={`px-3 py-1.5 rounded-full text-sm border transition-all ${
                      analysisMode === option.id
                        ? 'bg-accent-500/15 border-accent-500/50 text-accent-300'
                        : 'bg-dark-900/40 border-dark-700 text-dark-300 hover:border-dark-500'
                    }`}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
              <InputBox onSubmit={handleSubmit} isLoading={isLoading} />
            </div>

            {/* Settings Toggle */}
            <div className="text-center">
              <button
                onClick={() => setShowSettings(!showSettings)}
                className="text-sm text-zinc-500 hover:text-zinc-300 flex items-center gap-2 mx-auto
                           px-4 py-2 rounded-lg hover:bg-zinc-800/50 transition-all duration-200"
              >
                <svg
                  className={`w-4 h-4 transition-transform duration-300 ${showSettings ? 'rotate-180' : ''}`}
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                </svg>
                <span className="font-medium">
                  {showSettings ? 'Hide' : 'Show'} Advanced Settings
                </span>
              </button>
            </div>

            {/* Settings Panel */}
            {showSettings && (
              <div className="card p-6 animate-fade-in-up">
                <ModelSelector
                  selectedModels={selectedModels}
                  selectedAgents={selectedAgents}
                  onModelsChange={setSelectedModels}
                  onAgentsChange={setSelectedAgents}
                  disabled={isLoading}
                />
              </div>
            )}

            {/* Features Grid */}
            <div className="grid md:grid-cols-3 gap-6 mt-16">
              {[
                {
                  icon: (
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                  ),
                  title: 'Evidence Chains',
                  description: 'Every verdict backed by traceable, verifiable sources'
                },
                {
                  icon: (
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
                  ),
                  title: 'Multi-Model Council',
                  description: 'Multiple AI perspectives for balanced analysis'
                },
                {
                  icon: (
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                  ),
                  title: 'Downloadable Reports',
                  description: 'Export full evidence bundles for independent review'
                },
              ].map((feature, i) => (
                <div
                  key={i}
                  className="card p-6 text-center hover:border-zinc-600 transition-all duration-300 group"
                >
                  <div className="w-12 h-12 mx-auto mb-4 rounded-xl bg-zinc-800 flex items-center justify-center
                                  group-hover:bg-green-600/20 transition-colors duration-300">
                    <svg className="w-6 h-6 text-zinc-400 group-hover:text-green-400 transition-colors" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      {feature.icon}
                    </svg>
                  </div>
                  <h3 className="text-lg font-display text-white mb-2">{feature.title}</h3>
                  <p className="text-sm text-zinc-500">{feature.description}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {showProgress && status && (
          <div className="animate-fade-in-up">
            <ProgressView
              status={status}
              progress={progress}
              details={progressDetails}
              claim={currentClaim}
            />
          </div>
        )}

        {showResults && result && (
          <div className="animate-fade-in-up">
            <ResultsDisplay
              result={result as AnalysisResult}
              mode={analysisMode}
              onNewAnalysis={handleNewAnalysis}
              onDownloadBundle={handleDownloadBundle}
            />
          </div>
        )}

        {showError && (
          <div className="max-w-2xl mx-auto animate-fade-in-up">
            <div className="card-elevated p-8 border-red-500/30 text-center">
              <div className="w-16 h-16 mx-auto mb-6 rounded-full bg-red-500/10 flex items-center justify-center">
                <svg className="w-8 h-8 text-red-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                </svg>
              </div>
              <h3 className="text-xl font-display text-red-400 mb-3">Analysis Failed</h3>
              <p className="text-zinc-400 mb-6">{error}</p>
              <button
                onClick={handleNewAnalysis}
                className="btn-primary"
              >
                Try Again
              </button>
            </div>
          </div>
        )}

        {/* Clarification Dialog */}
        {needsClarification && clarificationData && (
          <ClarificationDialog
            claim={currentClaim}
            ambiguities={clarificationData.ambiguities}
            typicalInterpretation={clarificationData.typical_interpretation}
            onSubmit={handleClarificationSubmit}
            onUseTypical={handleUseTypicalInterpretation}
            onCancel={handleNewAnalysis}
          />
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-zinc-800 mt-auto">
        <div className="max-w-6xl mx-auto px-6 py-10">
          <div className="flex flex-col md:flex-row items-center justify-between gap-6">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-green-600 flex items-center justify-center">
                <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              </div>
              <span className="font-display text-white">The Narrative Ledger</span>
            </div>

            <div className="text-center md:text-left">
              <p className="text-sm text-zinc-500">
                Transparent, multi-perspective fact-checking
              </p>
              <p className="text-xs text-zinc-600 mt-1">
                All analyses include downloadable evidence bundles for independent verification
              </p>
            </div>

            <div className="flex items-center gap-4 text-sm text-zinc-500">
              <a href="#" className="hover:text-white transition-colors">Privacy</a>
              <a href="#" className="hover:text-white transition-colors">Terms</a>
              <a href="#" className="hover:text-white transition-colors">Contact</a>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}

export default App;
