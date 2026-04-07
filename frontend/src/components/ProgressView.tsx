// Analysis progress display

import type { AnalysisStatus } from '../types';

interface ProgressViewProps {
  status: AnalysisStatus;
  progress: number;
  details: string;
  claim: string;
}

const STAGES = [
  { key: 'decomposing', label: 'Claim Decomposition', description: 'Breaking down the claim into verifiable sub-claims' },
  { key: 'gathering_evidence', label: 'Evidence Gathering', description: 'Searching for relevant evidence' },
  { key: 'verifying', label: 'Evidence Verification', description: 'Assessing source credibility' },
  { key: 'analyzing', label: 'AI Council Analysis', description: 'Multiple models analyzing evidence' },
  { key: 'synthesizing', label: 'Synthesis', description: 'Generating final report' },
];

export function ProgressView({ status, progress, details, claim }: ProgressViewProps) {
  const currentStageIndex = STAGES.findIndex(s => s.key === status);

  return (
    <div className="w-full max-w-3xl mx-auto">
      <div className="card-elevated p-8">
        {/* Header */}
        <div className="mb-8 text-center">
          <div className="inline-flex items-center gap-2 mb-4">
            <div className="w-2 h-2 rounded-full bg-accent-500 animate-pulse" />
            <span className="text-sm text-accent-400 font-medium uppercase tracking-wider">Analyzing</span>
          </div>
          <h2 className="text-2xl font-display text-white mb-3">Processing Your Claim</h2>
          <p className="text-base text-dark-300 line-clamp-2 max-w-xl mx-auto">"{claim}"</p>
        </div>

        {/* Overall Progress Bar */}
        <div className="mb-8">
          <div className="flex justify-between text-sm mb-2">
            <span className="text-dark-400 font-medium">Overall Progress</span>
            <span className="text-white font-semibold">{Math.round(progress * 100)}%</span>
          </div>
          <div className="h-3 bg-dark-900 rounded-full overflow-hidden border border-dark-700">
            <div
              className="h-full bg-accent-500 transition-all duration-500 ease-out rounded-full"
              style={{ width: `${progress * 100}%` }}
            />
          </div>
        </div>

        {/* Stage List */}
        <div className="space-y-3">
          {STAGES.map((stage, index) => {
            const isComplete = index < currentStageIndex;
            const isCurrent = index === currentStageIndex;

            return (
              <div
                key={stage.key}
                className={`flex items-start gap-4 p-4 rounded-xl transition-all duration-300
                            ${isCurrent
                              ? 'bg-accent-500/10 border border-accent-500/30'
                              : isComplete
                                ? 'bg-dark-800/50 border border-dark-700/50'
                                : 'bg-dark-900/50 border border-dark-800/50'}`}
              >
                {/* Status Icon */}
                <div className="flex-shrink-0 mt-0.5">
                  {isComplete ? (
                    <div className="w-6 h-6 rounded-full bg-accent-500 flex items-center justify-center">
                      <svg className="w-3.5 h-3.5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                      </svg>
                    </div>
                  ) : isCurrent ? (
                    <div className="w-6 h-6 rounded-full bg-accent-500 animate-pulse-ring" />
                  ) : (
                    <div className="w-6 h-6 rounded-full bg-dark-700 border border-dark-600" />
                  )}
                </div>

                {/* Stage Info */}
                <div className="flex-1 min-w-0">
                  <div className={`text-sm font-semibold mb-1 ${
                    isCurrent ? 'text-white' : isComplete ? 'text-dark-200' : 'text-dark-500'
                  }`}>
                    {stage.label}
                  </div>
                  <div className={`text-xs ${isCurrent ? 'text-dark-300' : 'text-dark-500'}`}>
                    {isCurrent ? details || stage.description : stage.description}
                  </div>
                </div>

                {/* Status Badge */}
                {isCurrent && (
                  <span className="flex-shrink-0 text-xs px-3 py-1 bg-accent-500/20 text-accent-400
                                   rounded-full border border-accent-500/30 font-medium">
                    In Progress
                  </span>
                )}
                {isComplete && (
                  <span className="flex-shrink-0 text-xs px-3 py-1 bg-dark-700 text-dark-300
                                   rounded-full font-medium">
                    Complete
                  </span>
                )}
              </div>
            );
          })}
        </div>

        {/* Footer note */}
        <div className="mt-8 text-center">
          <div className="decorative-line w-24 mx-auto mb-4" />
          <p className="text-sm text-dark-500">
            Analysis typically takes 1-3 minutes depending on complexity
          </p>
        </div>
      </div>
    </div>
  );
}
