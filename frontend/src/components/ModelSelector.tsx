// Model and agent selection panel

import { AVAILABLE_MODELS, AVAILABLE_AGENTS } from '../types';

interface ModelSelectorProps {
  selectedModels: string[];
  selectedAgents: string[];
  onModelsChange: (models: string[]) => void;
  onAgentsChange: (agents: string[]) => void;
  disabled?: boolean;
}

export function ModelSelector({
  selectedModels,
  selectedAgents,
  onModelsChange,
  onAgentsChange,
  disabled = false,
}: ModelSelectorProps) {
  const toggleModel = (modelId: string) => {
    if (selectedModels.includes(modelId)) {
      if (selectedModels.length > 1) {
        onModelsChange(selectedModels.filter(m => m !== modelId));
      }
    } else if (selectedModels.length < 6) {
      onModelsChange([...selectedModels, modelId]);
    }
  };

  const toggleAgent = (agentId: string) => {
    if (selectedAgents.includes(agentId)) {
      onAgentsChange(selectedAgents.filter(a => a !== agentId));
    } else {
      onAgentsChange([...selectedAgents, agentId]);
    }
  };

  const selectRecommended = () => {
    onModelsChange(['groq-llama-3.3-70b', 'gemini-1.5-pro', 'ollama-llama3.2']);
  };

  const selectAutoAgents = () => {
    onAgentsChange(['auto']);
  };

  return (
    <div className="w-full max-w-3xl mx-auto space-y-6">
      {/* Model Selection */}
      <div className="bg-dark-800/50 border border-dark-700 rounded-xl p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-base font-display text-white">AI Council Models</h3>
          <button
            onClick={selectRecommended}
            disabled={disabled}
            className="text-xs text-accent-400 hover:text-accent-300 disabled:opacity-50
                       px-3 py-1 rounded-full border border-dark-600 hover:border-accent-500/50
                       transition-all duration-200"
          >
            Recommended (2 models)
          </button>
        </div>
        <p className="text-sm text-dark-400 mb-4">
          Select 2-6 models to analyze your claim from multiple perspectives
        </p>
        <div className="grid grid-cols-2 gap-3">
          {AVAILABLE_MODELS.map(model => (
            <label
              key={model.id}
              className={`flex items-center gap-3 p-3 rounded-lg cursor-pointer transition-all duration-200
                          ${selectedModels.includes(model.id)
                            ? 'bg-accent-600/15 border border-accent-500/50'
                            : 'bg-dark-900/50 border border-dark-700 hover:border-dark-500'}
                          ${disabled ? 'opacity-50 cursor-not-allowed' : ''}`}
            >
              <input
                type="checkbox"
                checked={selectedModels.includes(model.id)}
                onChange={() => toggleModel(model.id)}
                disabled={disabled}
                className="rounded border-dark-500 bg-dark-900 text-accent-500
                           focus:ring-accent-500 focus:ring-offset-0 focus:ring-offset-transparent"
              />
              <div>
                <div className="text-sm text-white font-medium">{model.name}</div>
                <div className="text-xs text-dark-400">{model.provider}</div>
              </div>
            </label>
          ))}
        </div>
        <p className="mt-4 text-xs text-dark-500 font-medium">
          Selected: {selectedModels.length}/6 models
        </p>
      </div>

      {/* Agent Selection */}
      <div className="bg-dark-800/50 border border-dark-700 rounded-xl p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-base font-display text-white">Evidence Agents</h3>
          <button
            onClick={selectAutoAgents}
            disabled={disabled}
            className="text-xs text-accent-400 hover:text-accent-300 disabled:opacity-50
                       px-3 py-1 rounded-full border border-dark-600 hover:border-accent-500/50
                       transition-all duration-200"
          >
            Auto-select
          </button>
        </div>
        <p className="text-sm text-dark-400 mb-4">
          Choose which evidence sources to search, or use auto-select
        </p>

        {selectedAgents.includes('auto') ? (
          <div className="p-4 bg-accent-500/10 border border-accent-500/30 rounded-lg
                          text-sm text-dark-200 flex items-center gap-3">
            <svg className="w-5 h-5 text-accent-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
            </svg>
            Auto-select enabled - agents will be chosen based on your claim
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-3">
            {AVAILABLE_AGENTS.map(agent => (
              <label
                key={agent.id}
                className={`flex items-start gap-3 p-3 rounded-lg cursor-pointer transition-all duration-200
                            ${selectedAgents.includes(agent.id)
                              ? 'bg-accent-600/15 border border-accent-500/50'
                              : 'bg-dark-900/50 border border-dark-700 hover:border-dark-500'}
                            ${disabled ? 'opacity-50 cursor-not-allowed' : ''}`}
              >
                <input
                  type="checkbox"
                  checked={selectedAgents.includes(agent.id)}
                  onChange={() => toggleAgent(agent.id)}
                  disabled={disabled}
                  className="mt-0.5 rounded border-dark-500 bg-dark-900 text-accent-500
                             focus:ring-accent-500 focus:ring-offset-0"
                />
                <div>
                  <div className="text-sm text-white font-medium">{agent.name}</div>
                  <div className="text-xs text-dark-400">{agent.description}</div>
                </div>
              </label>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
