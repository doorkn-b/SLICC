"""
AI Council Orchestrator

Coordinates multiple AI models to analyze the same evidence,
enabling multi-perspective analysis and consensus detection.
"""

import asyncio
from typing import Optional
import structlog

from backend.api.models import (
    ClaimDecomposition,
    EvidencePool,
    ModelAnalysis,
)
from backend.council.models.claude import ClaudeClient
from backend.council.models.openai_client import OpenAIClient
from backend.council.models.groq_client import GroqClient
from backend.council.models.ollama_client import OllamaClient
from backend.council.models.gemini_client import GeminiClient
from backend.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


# Model ID to client class mapping
MODEL_CLIENTS = {
    # Paid models
    "claude-sonnet-4-5": ("claude-sonnet-4-5-20250514", ClaudeClient),
    "claude-opus-4-1": ("claude-opus-4-1-20250415", ClaudeClient),
    "gpt-4o": ("gpt-4o", OpenAIClient),
    "gpt-4-turbo": ("gpt-4-turbo", OpenAIClient),

    # Free models
    "groq-llama-3.3-70b": ("llama-3.3-70b-versatile", GroqClient),
    "groq-llama-3.1-70b": ("llama-3.1-70b-versatile", GroqClient),
    "groq-mixtral": ("mixtral-8x7b-32768", GroqClient),
    "ollama-llama3.2": ("llama3.2", OllamaClient),
    "ollama-llama3.1": ("llama3.1:70b", OllamaClient),
    "gemini-1.5-pro": ("gemini-1.5-pro", GeminiClient),
    "gemini-1.5-flash": ("gemini-1.5-flash", GeminiClient),
}


class CouncilOrchestrator:
    """
    Orchestrates the AI Council - multiple models analyzing the same evidence.

    Key features:
    - Parallel model execution
    - Consistent prompting across models
    - Result aggregation
    """

    def __init__(self):
        self.logger = logger.bind(component="council")

    async def analyze(
        self,
        claim: str,
        decomposition: ClaimDecomposition,
        evidence_pool: EvidencePool,
        models: list[str]
    ) -> list[ModelAnalysis]:
        """
        Have multiple AI models analyze the claim and evidence.

        Args:
            claim: The original claim text
            decomposition: Parsed claim with sub-claims
            evidence_pool: Verified evidence
            models: List of model identifiers to use

        Returns:
            List of ModelAnalysis results from each model
        """
        self.logger.info(
            "Starting AI Council analysis",
            models=models,
            evidence_count=len(evidence_pool.evidence)
        )

        # Validate and filter models
        valid_models = [m for m in models if m in MODEL_CLIENTS]
        if not valid_models:
            valid_models = settings.default_models
            self.logger.warning(
                "No valid models specified, using defaults",
                defaults=valid_models
            )

        # Create model clients
        clients = []
        for model_name in valid_models:
            model_id, client_class = MODEL_CLIENTS[model_name]
            client = client_class(model_id=model_id)
            clients.append((model_name, client))

        # Run all analyses in parallel
        tasks = [
            self._run_model_analysis(name, client, claim, decomposition, evidence_pool)
            for name, client in clients
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Filter successful results
        analyses = []
        for i, result in enumerate(results):
            if isinstance(result, ModelAnalysis):
                analyses.append(result)
            elif isinstance(result, Exception):
                model_name = valid_models[i]
                self.logger.error(
                    "Model analysis failed",
                    model=model_name,
                    error=str(result)
                )

        self.logger.info(
            "AI Council analysis complete",
            successful_analyses=len(analyses),
            total_models=len(valid_models)
        )

        return analyses

    async def _run_model_analysis(
        self,
        model_name: str,
        client,
        claim: str,
        decomposition: ClaimDecomposition,
        evidence_pool: EvidencePool
    ) -> ModelAnalysis:
        """
        Run a single model's analysis with timeout handling.
        """
        try:
            # Set timeout for individual model
            return await asyncio.wait_for(
                client.analyze(claim, decomposition, evidence_pool),
                timeout=settings.agent_timeout_seconds
            )
        except asyncio.TimeoutError:
            self.logger.warning(
                "Model analysis timed out",
                model=model_name,
                timeout=settings.agent_timeout_seconds
            )
            # Return mock analysis on timeout
            return client._mock_analysis(claim)
