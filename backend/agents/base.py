"""
Base Agent class for evidence gathering.

All specialized agents inherit from this base class.
"""

import time
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Optional
import structlog

from backend.api.models import (
    AgentType,
    AgentResult,
    EvidencePiece,
    SubClaim,
)
from backend.config import get_settings
from backend.utils.hasher import hash_evidence

logger = structlog.get_logger()
settings = get_settings()


class BaseAgent(ABC):
    """
    Abstract base class for evidence-gathering agents.

    Each agent specializes in a particular type of evidence:
    - Legislative: Voting records, bills, committee actions
    - Media: News coverage, fact-checks
    - Social: Official social media statements
    - Video/Audio: Transcribed speeches, debates
    - Economic: Statistics, budget data
    - Academic: Research papers, policy studies
    """

    agent_type: AgentType
    timeout: int = 60

    def __init__(self):
        self.search_queries: list[str] = []
        self.logger = logger.bind(agent=self.agent_type.value)

    @abstractmethod
    async def gather(
        self,
        sub_claim: SubClaim,
        settings: Optional[dict] = None
    ) -> list[EvidencePiece]:
        """
        Gather evidence for a specific sub-claim.

        Args:
            sub_claim: The sub-claim to find evidence for
            settings: Optional settings (quality threshold, temporal range, etc.)

        Returns:
            List of evidence pieces found
        """
        pass

    async def execute(
        self,
        sub_claim: SubClaim,
        settings: Optional[dict] = None
    ) -> AgentResult:
        """
        Execute evidence gathering with timing and error handling.

        Args:
            sub_claim: The sub-claim to investigate
            settings: Optional execution settings

        Returns:
            AgentResult with findings, queries, timing, and status
        """
        start_time = time.time()
        self.search_queries = []

        try:
            self.logger.info(
                "Starting evidence gathering",
                sub_claim_id=sub_claim.id,
                claim=sub_claim.claim[:100]
            )

            findings = await self.gather(sub_claim, settings)

            execution_time = time.time() - start_time

            self.logger.info(
                "Evidence gathering complete",
                sub_claim_id=sub_claim.id,
                findings_count=len(findings),
                execution_time=round(execution_time, 2)
            )

            return AgentResult(
                agent_type=self.agent_type,
                sub_claim_id=sub_claim.id,
                findings=findings,
                cross_references=[],
                search_queries=self.search_queries,
                execution_time=execution_time,
                status="success" if findings else "no_results"
            )

        except TimeoutError:
            execution_time = time.time() - start_time
            self.logger.warning(
                "Agent timed out",
                sub_claim_id=sub_claim.id,
                timeout=self.timeout
            )
            return AgentResult(
                agent_type=self.agent_type,
                sub_claim_id=sub_claim.id,
                findings=[],
                cross_references=[],
                search_queries=self.search_queries,
                execution_time=execution_time,
                status="timeout",
                error_message=f"Timed out after {self.timeout}s"
            )

        except Exception as e:
            execution_time = time.time() - start_time
            self.logger.error(
                "Agent failed",
                sub_claim_id=sub_claim.id,
                error=str(e)
            )
            return AgentResult(
                agent_type=self.agent_type,
                sub_claim_id=sub_claim.id,
                findings=[],
                cross_references=[],
                search_queries=self.search_queries,
                execution_time=execution_time,
                status="failed",
                error_message=str(e)
            )

    def log_query(self, query: str):
        """Record a search query for provenance."""
        self.search_queries.append(query)

    def create_evidence(
        self,
        evidence_id: str,
        sub_claim_id: str,
        claim: str,
        source: str,
        source_url: str,
        evidence_type: str,
        confidence: float,
        extraction_method: str = "api",
        content: Optional[str] = None,
        metadata: Optional[dict] = None
    ) -> EvidencePiece:
        """
        Helper to create a properly formatted evidence piece.

        Automatically generates the content hash.
        """
        timestamp = datetime.utcnow()

        # Generate hash from source URL, content, timestamp, and method
        hash_content = content or claim
        evidence_hash = hash_evidence(
            source_url=source_url,
            content=hash_content,
            timestamp=timestamp,
            extraction_method=extraction_method
        )

        return EvidencePiece(
            evidence_id=evidence_id,
            agent_type=self.agent_type,
            sub_claim_id=sub_claim_id,
            claim=claim,
            content=content,
            source=source,
            source_url=source_url,
            timestamp=timestamp,
            extraction_method=extraction_method,
            confidence=confidence,
            evidence_type=evidence_type,
            hash=evidence_hash,
            metadata=metadata or {}
        )
