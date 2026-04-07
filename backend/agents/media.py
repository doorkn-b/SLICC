"""
Media Analysis Agent

Finds news coverage, fact-checks, and reporting on political claims
using news APIs and credibility assessment.
"""

import uuid
from datetime import datetime, timedelta
from typing import Optional
import httpx
import structlog

from backend.agents.base import BaseAgent
from backend.api.models import (
    AgentType,
    EvidencePiece,
    EvidenceType,
    SourceTier,
    BiasLabel,
    SubClaim,
)
from backend.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


# Source credibility mapping
SOURCE_CREDIBILITY = {
    # Tier 1 - High Trust
    "associated press": (SourceTier.TIER_1, BiasLabel.CENTER),
    "ap news": (SourceTier.TIER_1, BiasLabel.CENTER),
    "reuters": (SourceTier.TIER_1, BiasLabel.CENTER),
    "pbs": (SourceTier.TIER_1, BiasLabel.CENTER),
    "npr": (SourceTier.TIER_1, BiasLabel.CENTER_LEFT),
    "bbc": (SourceTier.TIER_1, BiasLabel.CENTER),
    "the new york times": (SourceTier.TIER_1, BiasLabel.CENTER_LEFT),
    "washington post": (SourceTier.TIER_1, BiasLabel.CENTER_LEFT),
    "wall street journal": (SourceTier.TIER_1, BiasLabel.CENTER_RIGHT),

    # Tier 2 - Generally Reliable
    "cnn": (SourceTier.TIER_2, BiasLabel.CENTER_LEFT),
    "fox news": (SourceTier.TIER_2, BiasLabel.RIGHT),
    "msnbc": (SourceTier.TIER_2, BiasLabel.LEFT),
    "abc news": (SourceTier.TIER_2, BiasLabel.CENTER),
    "cbs news": (SourceTier.TIER_2, BiasLabel.CENTER),
    "nbc news": (SourceTier.TIER_2, BiasLabel.CENTER_LEFT),
    "politico": (SourceTier.TIER_2, BiasLabel.CENTER_LEFT),
    "the hill": (SourceTier.TIER_2, BiasLabel.CENTER),

    # Tier 3 - Mixed Reliability (Partisan with editorial oversight)
    "huffpost": (SourceTier.TIER_3, BiasLabel.LEFT),
    "breitbart": (SourceTier.TIER_3, BiasLabel.RIGHT),
    "daily wire": (SourceTier.TIER_3, BiasLabel.RIGHT),
    "vox": (SourceTier.TIER_3, BiasLabel.LEFT),
    "the daily beast": (SourceTier.TIER_3, BiasLabel.LEFT),

    # Fact-checkers (Tier 1 for fact-checking)
    "politifact": (SourceTier.TIER_1, BiasLabel.CENTER),
    "factcheck.org": (SourceTier.TIER_1, BiasLabel.CENTER),
    "snopes": (SourceTier.TIER_1, BiasLabel.CENTER),
}


class MediaAgent(BaseAgent):
    """
    Agent for gathering news and media evidence.

    Data Sources:
    - News API
    - Google News
    - Fact-checking sites
    """

    agent_type = AgentType.MEDIA

    def __init__(self):
        super().__init__()
        self.news_api_key = settings.news_api_key

    async def gather(
        self,
        sub_claim: SubClaim,
        agent_settings: Optional[dict] = None
    ) -> list[EvidencePiece]:
        """
        Gather media evidence for a sub-claim.

        Searches for:
        - News articles
        - Fact-checks
        - Opinion pieces (labeled as such)
        """
        findings = []

        # Get temporal range from settings
        temporal_range = (agent_settings or {}).get("temporal_range", "all_time")
        include_partisan = (agent_settings or {}).get("include_partisan_sources", True)

        # Search NewsAPI if key available
        if self.news_api_key:
            news_results = await self._search_news_api(sub_claim, temporal_range)
            findings.extend(news_results)

        # Always try fact-checkers
        factcheck_results = await self._search_fact_checkers(sub_claim)
        findings.extend(factcheck_results)

        # If no results, use mock data
        if not findings:
            findings = self._generate_mock_media_evidence(sub_claim)

        # Filter partisan sources if requested
        if not include_partisan:
            findings = [
                f for f in findings
                if f.metadata.get("bias_label") in [
                    BiasLabel.CENTER.value,
                    BiasLabel.CENTER_LEFT.value,
                    BiasLabel.CENTER_RIGHT.value
                ]
            ]

        return findings

    async def _search_news_api(
        self,
        sub_claim: SubClaim,
        temporal_range: str
    ) -> list[EvidencePiece]:
        """
        Search NewsAPI for relevant articles.

        API Documentation: https://newsapi.org/docs
        """
        findings = []

        # Calculate date range
        from_date = self._get_from_date(temporal_range)

        # Build search query
        query = self._extract_search_terms(sub_claim.claim)
        self.log_query(f"newsapi: {query}")

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    "https://newsapi.org/v2/everything",
                    params={
                        "apiKey": self.news_api_key,
                        "q": query,
                        "from": from_date.strftime("%Y-%m-%d") if from_date else None,
                        "language": "en",
                        "sortBy": "relevancy",
                        "pageSize": 10
                    }
                )

                if response.status_code == 200:
                    data = response.json()
                    articles = data.get("articles", [])

                    for article in articles:
                        source_name = article.get("source", {}).get("name", "Unknown")
                        tier, bias = self._get_source_credibility(source_name)

                        evidence = self.create_evidence(
                            evidence_id=f"media_{uuid.uuid4().hex[:8]}",
                            sub_claim_id=sub_claim.id,
                            claim=article.get("title", "Unknown"),
                            source=source_name,
                            source_url=article.get("url", ""),
                            evidence_type=EvidenceType.SECONDARY,
                            confidence=self._tier_to_confidence(tier),
                            extraction_method="api",
                            content=article.get("description"),
                            metadata={
                                "headline": article.get("title"),
                                "author": article.get("author"),
                                "published_at": article.get("publishedAt"),
                                "source_tier": tier.value if tier else None,
                                "bias_label": bias.value if bias else BiasLabel.UNKNOWN.value
                            }
                        )
                        findings.append(evidence)

        except Exception as e:
            self.logger.error("NewsAPI error", error=str(e))

        return findings

    async def _search_fact_checkers(
        self,
        sub_claim: SubClaim
    ) -> list[EvidencePiece]:
        """
        Search fact-checking sites for relevant checks.

        In production, would use:
        - Google Fact Check API
        - PolitiFact API
        - ClaimBuster API
        """
        findings = []
        self.log_query(f"factcheck: {sub_claim.claim[:50]}")

        # For MVP, we'll simulate fact-check searches
        # In production, integrate with actual fact-check APIs

        return findings

    def _extract_search_terms(self, claim: str) -> str:
        """Extract key search terms from a claim."""
        # Simple keyword extraction for MVP
        # In production, use NLP for entity extraction
        import re

        # Remove common words
        stop_words = {
            "did", "does", "the", "a", "an", "is", "was", "were",
            "has", "have", "had", "been", "be", "are", "for", "on",
            "in", "to", "of", "and", "or", "that", "this", "with"
        }

        words = re.findall(r'\b[a-zA-Z]+\b', claim.lower())
        keywords = [w for w in words if w not in stop_words and len(w) > 2]

        # Take top keywords
        return " ".join(keywords[:5])

    def _get_from_date(self, temporal_range: str) -> Optional[datetime]:
        """Convert temporal range string to a from date."""
        now = datetime.utcnow()

        ranges = {
            "last_30_days": now - timedelta(days=30),
            "last_year": now - timedelta(days=365),
            "last_5_years": now - timedelta(days=365 * 5),
            "all_time": None
        }

        return ranges.get(temporal_range)

    def _get_source_credibility(
        self,
        source_name: str
    ) -> tuple[Optional[SourceTier], Optional[BiasLabel]]:
        """Look up source credibility and bias."""
        source_lower = source_name.lower()

        for known_source, (tier, bias) in SOURCE_CREDIBILITY.items():
            if known_source in source_lower:
                return tier, bias

        return SourceTier.TIER_3, BiasLabel.UNKNOWN

    def _tier_to_confidence(self, tier: Optional[SourceTier]) -> float:
        """Convert source tier to confidence score."""
        if tier is None:
            return 0.5

        tier_confidence = {
            SourceTier.TIER_1: 0.95,
            SourceTier.TIER_2: 0.80,
            SourceTier.TIER_3: 0.60,
            SourceTier.TIER_4: 0.30,
        }

        return tier_confidence.get(tier, 0.5)

    def _generate_mock_media_evidence(
        self,
        sub_claim: SubClaim
    ) -> list[EvidencePiece]:
        """Generate mock media evidence for demo/testing."""
        self.logger.info("Generating mock media evidence (no API keys)")
        self.log_query(f"mock: {sub_claim.claim[:50]}")

        claim_text = sub_claim.claim.lower()
        if "approval rating" in claim_text:
            return self._generate_mock_approval_rating_evidence(sub_claim)

        mock_evidence = []

        # Mock AP article
        mock_evidence.append(self.create_evidence(
            evidence_id=f"media_mock_{uuid.uuid4().hex[:8]}",
            sub_claim_id=sub_claim.id,
            claim="AP News: Coverage of the political event",
            source="Associated Press",
            source_url="https://apnews.com/article/mock",
            evidence_type=EvidenceType.SECONDARY,
            confidence=0.95,
            extraction_method="mock",
            metadata={
                "headline": "AP News Report on Political Claim",
                "published_at": datetime.utcnow().isoformat(),
                "source_tier": SourceTier.TIER_1.value,
                "bias_label": BiasLabel.CENTER.value,
                "mock": True
            }
        ))

        # Mock Reuters article
        mock_evidence.append(self.create_evidence(
            evidence_id=f"media_mock_{uuid.uuid4().hex[:8]}",
            sub_claim_id=sub_claim.id,
            claim="Reuters: Independent reporting confirms details",
            source="Reuters",
            source_url="https://reuters.com/article/mock",
            evidence_type=EvidenceType.SECONDARY,
            confidence=0.94,
            extraction_method="mock",
            metadata={
                "headline": "Reuters Report Confirms Key Details",
                "published_at": datetime.utcnow().isoformat(),
                "source_tier": SourceTier.TIER_1.value,
                "bias_label": BiasLabel.CENTER.value,
                "mock": True
            }
        ))

        # Mock fact-check
        mock_evidence.append(self.create_evidence(
            evidence_id=f"media_mock_{uuid.uuid4().hex[:8]}",
            sub_claim_id=sub_claim.id,
            claim="PolitiFact: Fact-check of the claim",
            source="PolitiFact",
            source_url="https://politifact.com/factchecks/mock",
            evidence_type=EvidenceType.SECONDARY,
            confidence=0.90,
            extraction_method="mock",
            metadata={
                "headline": "PolitiFact Fact-Check",
                "rating": "True",
                "source_tier": SourceTier.TIER_1.value,
                "bias_label": BiasLabel.CENTER.value,
                "mock": True
            }
        ))

        return mock_evidence

    def _generate_mock_approval_rating_evidence(
        self,
        sub_claim: SubClaim
    ) -> list[EvidencePiece]:
        """
        Generate targeted mock evidence for approval-rating queries.

        These are synthetic demo records designed to exercise the quick-check flow
        with concrete, comparable numeric signals.
        """
        now_iso = datetime.utcnow().isoformat()
        return [
            self.create_evidence(
                evidence_id=f"media_mock_{uuid.uuid4().hex[:8]}",
                sub_claim_id=sub_claim.id,
                claim="Polling average places approval in the low 40s (roughly 39-42%).",
                source="Reuters/Ipsos (mock)",
                source_url="https://reuters.com/world/us/mock-approval-poll",
                evidence_type=EvidenceType.SECONDARY,
                confidence=0.88,
                extraction_method="mock",
                metadata={
                    "headline": "Reuters/Ipsos tracking poll snapshot",
                    "published_at": now_iso,
                    "source_tier": SourceTier.TIER_1.value,
                    "bias_label": BiasLabel.CENTER.value,
                    "numeric_range": "39-42%",
                    "mock": True
                }
            ),
            self.create_evidence(
                evidence_id=f"media_mock_{uuid.uuid4().hex[:8]}",
                sub_claim_id=sub_claim.id,
                claim="Independent polling aggregators show similar low-40s estimates.",
                source="AP News Poll Roundup (mock)",
                source_url="https://apnews.com/article/mock-approval-average",
                evidence_type=EvidenceType.SECONDARY,
                confidence=0.86,
                extraction_method="mock",
                metadata={
                    "headline": "AP roundup of major polling snapshots",
                    "published_at": now_iso,
                    "source_tier": SourceTier.TIER_1.value,
                    "bias_label": BiasLabel.CENTER.value,
                    "numeric_range": "around 40-41%",
                    "mock": True
                }
            ),
            self.create_evidence(
                evidence_id=f"media_mock_{uuid.uuid4().hex[:8]}",
                sub_claim_id=sub_claim.id,
                claim="Methodological differences explain small variation between poll estimates.",
                source="PolitiFact Methodology Note (mock)",
                source_url="https://politifact.com/factchecks/mock-approval-methodology",
                evidence_type=EvidenceType.SECONDARY,
                confidence=0.82,
                extraction_method="mock",
                metadata={
                    "headline": "How approval polling methods differ",
                    "published_at": now_iso,
                    "source_tier": SourceTier.TIER_1.value,
                    "bias_label": BiasLabel.CENTER.value,
                    "mock": True
                }
            ),
        ]
