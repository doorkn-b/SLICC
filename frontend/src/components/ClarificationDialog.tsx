// Component for collecting clarifications on ambiguous claims

import { useState } from 'react';
import type { Ambiguity } from '../types';

interface ClarificationDialogProps {
  claim: string;
  ambiguities: Ambiguity[];
  typicalInterpretation?: Record<string, string>;
  onSubmit: (clarifications: Record<string, string>) => void;
  onUseTypical?: (clarifications: Record<string, string>) => void;
  onCancel: () => void;
}

export function ClarificationDialog({
  claim,
  ambiguities,
  typicalInterpretation,
  onSubmit,
  onUseTypical,
  onCancel,
}: ClarificationDialogProps) {
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const allAnswered = ambiguities.every((_, index) => answers[index.toString()]);

  const handleOptionSelect = (ambiguityIndex: number, option: string) => {
    setAnswers((prev) => ({
      ...prev,
      [ambiguityIndex.toString()]: option,
    }));
  };

  const handleSubmit = () => {
    // Check if all questions are answered
    if (!allAnswered) {
      return;
    }

    onSubmit(answers);
  };

  return (
    <div className="fixed inset-0 bg-dark-950/90 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <div className="card-elevated max-w-2xl w-full max-h-[90vh] overflow-hidden animate-fade-in-up">
        {/* Header */}
        <div className="border-b border-dark-700 p-6">
          <div className="flex items-center gap-3 mb-2">
            <div className="w-10 h-10 rounded-xl bg-amber-500/10 flex items-center justify-center">
              <svg className="w-5 h-5 text-amber-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8.228 9c.549-1.165 2.03-2 3.772-2 2.21 0 4 1.343 4 3 0 1.4-1.278 2.575-3.006 2.907-.542.104-.994.54-.994 1.093m0 3h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            </div>
            <div>
              <h2 className="text-2xl font-display text-white">
                Clarification Needed
              </h2>
              <p className="text-sm text-dark-400">
                Your claim needs some clarification for accurate analysis
              </p>
            </div>
          </div>
        </div>

        {/* Original Claim */}
        <div className="px-6 py-4 border-b border-dark-800 bg-dark-900/50">
          <p className="text-xs font-medium text-dark-500 uppercase tracking-wider mb-1">Original Claim</p>
          <p className="text-base text-dark-200 italic">"{claim}"</p>
        </div>

        {/* Questions - Scrollable */}
        <div className="p-6 space-y-6 max-h-[50vh] overflow-y-auto">
          {ambiguities.map((ambiguity, index) => (
            <div key={index} className="space-y-4">
              <div className="flex items-start gap-3">
                <span className="flex-shrink-0 w-7 h-7 rounded-lg bg-accent-500/15 text-accent-400
                                 text-sm font-semibold flex items-center justify-center">
                  {index + 1}
                </span>
                <div className="flex-1">
                  <p className="text-base font-medium text-white">
                    {ambiguity.question}
                  </p>
                  <p className="text-xs text-dark-500 mt-1 uppercase tracking-wider">
                    Type: {ambiguity.type}
                  </p>
                </div>
              </div>

              {/* Options */}
              <div className="ml-10 space-y-2">
                {ambiguity.options.map((option, optionIndex) => (
                  <label
                    key={optionIndex}
                    className={`
                      flex items-center gap-3 p-4 rounded-xl border-2 cursor-pointer transition-all duration-200
                      ${
                        answers[index.toString()] === option
                          ? 'border-accent-500/50 bg-accent-500/10'
                          : 'border-dark-700 hover:border-dark-600 bg-dark-900/30'
                      }
                    `}
                  >
                    <input
                      type="radio"
                      name={`ambiguity-${index}`}
                      value={option}
                      checked={answers[index.toString()] === option}
                      onChange={() => handleOptionSelect(index, option)}
                      className="w-4 h-4 text-accent-500 border-dark-500 bg-dark-900
                                 focus:ring-accent-500 focus:ring-offset-0"
                    />
                    <span className={`text-sm ${
                      answers[index.toString()] === option ? 'text-white' : 'text-dark-300'
                    }`}>
                      {option}
                    </span>
                  </label>
                ))}
              </div>
            </div>
          ))}
        </div>

        {/* Footer */}
        <div className="border-t border-dark-700 p-6 flex justify-end gap-3 bg-dark-900/30">
          {onUseTypical && typicalInterpretation && (
            <button
              onClick={() => onUseTypical(typicalInterpretation)}
              className="btn-secondary"
            >
              Use Typical Interpretation
            </button>
          )}
          <button
            onClick={onCancel}
            className="btn-secondary"
          >
            Cancel
          </button>
          <button
            onClick={handleSubmit}
            disabled={!allAnswered}
            className="btn-primary"
          >
            Continue Analysis
          </button>
        </div>
      </div>
    </div>
  );
}
