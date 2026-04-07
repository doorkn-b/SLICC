// Results display component

import type { AnalysisMode, AnalysisResult, Verdict } from '../types';

interface ResultsDisplayProps {
  result: AnalysisResult;
  mode: AnalysisMode;
  onNewAnalysis: () => void;
  onDownloadBundle: (bundleId: string) => void;
}

const VERDICT_STYLES: Record<Verdict, { bg: string; text: string; border: string }> = {
  TRUE: {
    bg: 'bg-accent-500/15',
    text: 'text-accent-400',
    border: 'border-accent-500/50',
  },
  FALSE: {
    bg: 'bg-red-500/15',
    text: 'text-red-400',
    border: 'border-red-500/50',
  },
  PARTIALLY_TRUE: {
    bg: 'bg-amber-500/15',
    text: 'text-amber-400',
    border: 'border-amber-500/50',
  },
  UNVERIFIABLE: {
    bg: 'bg-dark-500/15',
    text: 'text-dark-300',
    border: 'border-dark-500/50',
  },
};

const VERDICT_LABELS: Record<Verdict, string> = {
  TRUE: 'True',
  FALSE: 'False',
  PARTIALLY_TRUE: 'Partially True',
  UNVERIFIABLE: 'Unverifiable',
};

function prettyLabel(label: string) {
  return label.split('_').join(' ').replace(/\b\w/g, (c: string) => c.toUpperCase());
}

export function ResultsDisplay({
  result,
  mode,
  onNewAnalysis,
  onDownloadBundle,
}: ResultsDisplayProps) {
  const {
    executive_summary,
    model_opinions,
    evidence_summary,
    caveats_and_context,
    disagreements,
    uncertainty_disclosure,
    source_quality_breakdown,
    evidence_provenance,
    evidence_catalog,
    alternative_interpretations,
    full_model_analyses,
    chain_integrity,
  } = result;

  const verdictStyle = VERDICT_STYLES[executive_summary.verdict];
  const isQuick = mode === 'quick_check';
  const isDeep = mode === 'deep_analysis';

  return (
    <div className="w-full max-w-4xl mx-auto space-y-6">
      <div className={`card-elevated ${verdictStyle.bg} border ${verdictStyle.border} p-8`}>
        <div className="flex items-start justify-between gap-6 mb-6">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className={`w-3 h-3 rounded-full ${verdictStyle.text.replace('text-', 'bg-')}`} />
              <span className="text-sm text-dark-400 font-medium uppercase tracking-wider">Verdict</span>
            </div>
            <div className={`text-3xl font-display font-bold ${verdictStyle.text}`}>
              {VERDICT_LABELS[executive_summary.verdict]}
            </div>
            <div className="text-sm text-dark-400 mt-3 flex flex-wrap gap-4">
              <span>Confidence: {executive_summary.confidence}%</span>
              <span>
                Consensus:{' '}
                {executive_summary.consensus_type === 'strong'
                  ? 'Strong'
                  : executive_summary.consensus_type === 'weak'
                    ? 'Weak'
                    : 'Mixed'}
              </span>
              <span>Evidence Quality: {executive_summary.evidence_quality}</span>
            </div>
          </div>
          <button onClick={onNewAnalysis} className="btn-secondary flex-shrink-0">
            New Analysis
          </button>
        </div>
        <p className="text-dark-100 text-lg leading-relaxed">{executive_summary.summary}</p>
      </div>

      {uncertainty_disclosure && (
        <div className="card p-6 space-y-4">
          <h3 className="text-lg font-display text-white">Structured Uncertainty</h3>
          <p className="text-sm text-dark-200">{uncertainty_disclosure.confidence_statement}</p>

          {uncertainty_disclosure.assumptions.length > 0 && (
            <div>
              <p className="text-xs text-dark-400 uppercase tracking-wider mb-2">Assumptions</p>
              <ul className="space-y-1 text-sm text-dark-300">
                {uncertainty_disclosure.assumptions.map((item, idx) => (
                  <li key={idx}>• {item}</li>
                ))}
              </ul>
            </div>
          )}

          {!isQuick && (
            <>
              <div>
                <p className="text-xs text-dark-400 uppercase tracking-wider mb-2">Unavailable Evidence</p>
                <ul className="space-y-1 text-sm text-dark-300">
                  {uncertainty_disclosure.unavailable_evidence.map((item, idx) => (
                    <li key={idx}>• {item}</li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="text-xs text-dark-400 uppercase tracking-wider mb-2">Conditions That Could Change The Verdict</p>
                <ul className="space-y-1 text-sm text-dark-300">
                  {uncertainty_disclosure.change_conditions.map((item, idx) => (
                    <li key={idx}>• {item}</li>
                  ))}
                </ul>
              </div>
            </>
          )}
        </div>
      )}

      {isQuick && model_opinions.length > 0 && (
        <div className="card p-6">
          <h3 className="text-lg font-display text-white mb-3">AI Summary</h3>
          <p className="text-sm text-dark-300 mb-3">
            {full_model_analyses?.[0]?.analysis || model_opinions[0].key_points[0] || 'No concise summary returned.'}
          </p>
          <div className="text-xs text-dark-400 mb-1">
            Model: <span className="text-dark-200">{full_model_analyses?.[0]?.model || model_opinions[0].model}</span>
          </div>
          <div className="text-xs text-dark-400">
            Confidence: <span className="text-dark-200">{full_model_analyses?.[0]?.confidence ?? model_opinions[0].confidence}%</span>
          </div>
        </div>
      )}

      {evidence_catalog && evidence_catalog.length > 0 && (
        <div className="card p-6">
          <h3 className="text-lg font-display text-white mb-4">Evidence Pieces</h3>
          <div className="space-y-3 max-h-[28rem] overflow-auto pr-1">
            {evidence_catalog.map((e, idx) => (
              <div key={idx} className="bg-dark-900/50 border border-dark-700 rounded-xl p-4">
                <div className="flex items-start justify-between gap-3 mb-2">
                  <p className="text-sm text-dark-100 font-medium">{e.source}</p>
                  <span className="text-[10px] uppercase tracking-wider text-dark-400">{e.agent_type}</span>
                </div>
                <p className="text-xs text-dark-300 mb-2">{e.claim}</p>
                <div className="flex flex-wrap gap-3 text-[11px] text-dark-400 mb-2">
                  {typeof e.credibility_score === 'number' && <span>Credibility: {e.credibility_score}</span>}
                  {e.verification_status && <span>Status: {e.verification_status}</span>}
                  {typeof e.cross_reference_count === 'number' && <span>Cross-refs: {e.cross_reference_count}</span>}
                </div>
                <a
                  href={e.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs text-accent-300 hover:text-accent-200 break-all"
                >
                  {e.source_url}
                </a>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="card p-6">
        <h3 className="text-lg font-display text-white mb-4">Source Quality Signals</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {Object.entries(source_quality_breakdown || {}).map(([label, count]) => (
            <div key={label} className="bg-dark-900/50 border border-dark-700 rounded-xl p-4 text-center">
              <div className="text-2xl font-semibold text-white">{count}</div>
              <div className="text-xs text-dark-400">{prettyLabel(label)}</div>
            </div>
          ))}
        </div>
        {!isQuick && evidence_provenance && evidence_provenance.length > 0 && (
          <div className="mt-5 space-y-2">
            {evidence_provenance.slice(0, 6).map((row, idx) => (
              <div key={idx} className="text-sm text-dark-300 flex justify-between border-b border-dark-800 pb-1">
                <span>{row.source}</span>
                <span className="text-dark-400">
                  {prettyLabel(row.label)} • {row.count}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      {!isQuick && (
        <div className="card p-6">
          <h3 className="text-lg font-display text-white mb-4">AI Council Analysis</h3>
          <div className="grid gap-4">
            {model_opinions.map((opinion, i) => {
              const opinionStyle = VERDICT_STYLES[opinion.verdict];
              return (
                <div key={i} className="bg-dark-900/50 rounded-xl p-5 border border-dark-700">
                  <div className="flex items-center justify-between mb-3">
                    <span className="font-semibold text-white">{opinion.model}</span>
                    <div className="flex items-center gap-3">
                      <span className={`px-3 py-1 rounded-full text-xs font-medium ${opinionStyle.bg} ${opinionStyle.text} border ${opinionStyle.border}`}>
                        {VERDICT_LABELS[opinion.verdict]}
                      </span>
                      <span className="text-sm text-dark-400 font-medium">{opinion.confidence}%</span>
                    </div>
                  </div>
                  <ul className="text-sm text-dark-300 space-y-2">
                    {opinion.key_points.map((point, j) => (
                      <li key={j}>• {point}</li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {disagreements.length > 0 && !isQuick && (
        <div className="card p-6">
          <h3 className="text-lg font-display text-amber-400 mb-3">Model Disagreements</h3>
          <div className="space-y-2">
            {disagreements.map((d, i) => (
              <p key={i} className="text-sm text-dark-200">
                {d.models.join(', ')} concluded <span className="text-amber-300">{d.minority_verdict}</span>
              </p>
            ))}
          </div>
        </div>
      )}

      <div className="card p-6">
        <h3 className="text-lg font-display text-white mb-4">Evidence Summary</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="bg-dark-900/50 border border-dark-700 rounded-xl p-4 text-center">
            <div className="text-3xl font-bold text-white mb-1">{evidence_summary.total_evidence_pieces}</div>
            <div className="text-xs text-dark-400">Total Evidence</div>
          </div>
          <div className="bg-dark-900/50 border border-dark-700 rounded-xl p-4 text-center">
            <div className="text-3xl font-bold text-accent-400 mb-1">{evidence_summary.primary_sources}</div>
            <div className="text-xs text-dark-400">Primary Sources</div>
          </div>
          <div className="bg-dark-900/50 border border-dark-700 rounded-xl p-4 text-center">
            <div className="text-3xl font-bold text-dark-200 mb-1">{evidence_summary.secondary_sources}</div>
            <div className="text-xs text-dark-400">Secondary Sources</div>
          </div>
          <div className="bg-dark-900/50 border border-dark-700 rounded-xl p-4 text-center">
            <div className="text-3xl font-bold text-white mb-1">{evidence_summary.quality_grade}</div>
            <div className="text-xs text-dark-400">Quality Grade</div>
          </div>
        </div>
      </div>

      {alternative_interpretations && alternative_interpretations.length > 0 && !isQuick && (
        <div className="card p-6">
          <h3 className="text-lg font-display text-white mb-4">Alternative Interpretations</h3>
          <div className="space-y-4">
            {alternative_interpretations.map((row, idx) => (
              <div key={idx} className="bg-dark-900/50 border border-dark-700 rounded-xl p-4">
                <p className="text-sm text-dark-200 mb-2">{row.question}</p>
                <p className="text-xs text-accent-300 mb-2">Selected: {row.selected}</p>
                {row.alternatives.length > 0 && (
                  <p className="text-xs text-dark-400">Alternatives: {row.alternatives.join(' | ')}</p>
                )}
                <p className="text-xs text-amber-300 mt-2">{row.potential_impact}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {caveats_and_context.length > 0 && !isQuick && (
        <div className="card p-6">
          <h3 className="text-lg font-display text-white mb-3">Caveats & Context</h3>
          <ul className="space-y-2 text-sm text-dark-300">
            {caveats_and_context.map((caveat, i) => (
              <li key={i}>• {caveat}</li>
            ))}
          </ul>
        </div>
      )}

      {isDeep && full_model_analyses && full_model_analyses.length > 0 && (
        <div className="card p-6">
          <h3 className="text-lg font-display text-white mb-4">Deep Analysis Details</h3>
          <div className="space-y-4">
            {full_model_analyses.map((analysis, idx) => (
              <div key={idx} className="bg-dark-900/50 border border-dark-700 rounded-xl p-4">
                <p className="text-sm text-white font-semibold mb-2">{analysis.model}</p>
                <p className="text-xs text-dark-400 mb-2">
                  {VERDICT_LABELS[analysis.verdict]} • {analysis.confidence}%
                </p>
                <p className="text-sm text-dark-300">{analysis.analysis}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {isDeep && chain_integrity && (
        <div className="card p-6">
          <h3 className="text-lg font-display text-white mb-3">Hash-Chain Integrity</h3>
          <p className="text-sm text-dark-300 mb-1">Events: {chain_integrity.events_count}</p>
          <p className="text-sm text-dark-300 mb-1">
            Chain Valid: {chain_integrity.hash_chain_valid ? 'Yes' : 'No'}
          </p>
          <p className="text-xs text-dark-500 font-mono break-all">
            Final Hash: {chain_integrity.final_chain_hash}
          </p>
        </div>
      )}

      {result.evidence_bundle_available && (
        <div className="card p-6 flex items-center justify-between gap-6">
          <div>
            <h3 className="text-lg font-display text-white">Evidence Bundle</h3>
            <p className="text-sm text-dark-400">
              Download full report, trace SQLite DB, and manifest for independent verification.
            </p>
            <p className="text-xs text-dark-500 mt-1 font-mono">
              Hash: {result.reproducibility_hash.slice(0, 24)}...
            </p>
          </div>
          <button
            className="btn-primary"
            disabled={!result.bundle_id}
            onClick={() => result.bundle_id && onDownloadBundle(result.bundle_id)}
          >
            Download Bundle
          </button>
        </div>
      )}
    </div>
  );
}
