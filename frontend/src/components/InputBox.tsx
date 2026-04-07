// Main input box for political claims

import { useState, type FormEvent } from 'react';

interface InputBoxProps {
  onSubmit: (claim: string) => void;
  isLoading: boolean;
}

const EXAMPLE_CLAIMS = [
  "Did Senator Elizabeth Warren vote for the Infrastructure Investment and Jobs Act?",
  "What is Joe Biden's approval rating?",
  "Did inflation decrease during Biden's presidency?",
];

export function InputBox({ onSubmit, isLoading }: InputBoxProps) {
  const [claim, setClaim] = useState('');

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (claim.trim() && !isLoading) {
      onSubmit(claim.trim());
    }
  };

  const handleExampleClick = (example: string) => {
    setClaim(example);
  };

  return (
    <div className="w-full max-w-3xl mx-auto">
      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="relative">
          <textarea
            value={claim}
            onChange={(e) => setClaim(e.target.value)}
            placeholder="Enter a political claim to verify..."
            disabled={isLoading}
            maxLength={2000}
            rows={4}
            style={{
              backgroundColor: '#27272a',
              color: '#f4f4f5',
            }}
            className="w-full px-5 py-4 border border-zinc-600 rounded-xl
                       placeholder-zinc-500 resize-none
                       focus:outline-none focus:ring-2 focus:ring-green-500/30 focus:border-green-500
                       disabled:opacity-50 disabled:cursor-not-allowed
                       transition-all duration-200 text-lg leading-relaxed"
          />
          <div className="absolute bottom-3 right-4 text-xs text-zinc-500 font-medium">
            {claim.length}/2000
          </div>
        </div>

        <button
          type="submit"
          disabled={!claim.trim() || isLoading}
          className="btn-primary w-full py-4 text-lg flex items-center justify-center gap-3
                     disabled:bg-zinc-700 disabled:border-zinc-600 disabled:shadow-none disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isLoading ? (
            <>
              <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
              </svg>
              <span>Analyzing...</span>
            </>
          ) : (
            <>
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
              </svg>
              <span>Analyze Claim</span>
            </>
          )}
        </button>
      </form>

      {/* Example claims */}
      <div className="mt-8">
        <p className="text-sm text-zinc-400 mb-3 font-medium">Try an example:</p>
        <div className="flex flex-wrap gap-3">
          {EXAMPLE_CLAIMS.map((example, i) => (
            <button
              key={i}
              onClick={() => handleExampleClick(example)}
              disabled={isLoading}
              style={{ backgroundColor: '#27272a' }}
              className="text-sm px-4 py-2 border border-zinc-600 hover:border-zinc-500
                         rounded-full text-zinc-300 hover:text-white transition-all duration-200
                         disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {example.length > 50 ? example.slice(0, 50) + '...' : example}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
