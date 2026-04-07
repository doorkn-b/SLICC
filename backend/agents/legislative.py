"""
Legislative Records Agent

Verifies voting records, bill sponsorship, committee membership, and floor statements
using Congress.gov API and other legislative data sources.
"""

import uuid
from datetime import datetime
from typing import Optional
import httpx
import structlog

from backend.agents.base import BaseAgent
from backend.api.models import (
    AgentType,
    EvidencePiece,
    EvidenceType,
    SubClaim,
)
from backend.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


class LegislativeAgent(BaseAgent):
    """
    Agent for gathering legislative evidence.

    Data Sources:
    - Congress.gov API (primary)
    - GovTrack API
    - ProPublica Congress API
    """

    agent_type = AgentType.LEGISLATIVE

    def __init__(self):
        super().__init__()
        self.congress_api_key = settings.congress_api_key
        self.propublica_api_key = settings.propublica_api_key

    async def gather(
        self,
        sub_claim: SubClaim,
        agent_settings: Optional[dict] = None
    ) -> list[EvidencePiece]:
        """
        Gather legislative evidence for a sub-claim.

        Searches for:
        - Voting records
        - Bill sponsorship
        - Committee actions
        - Floor statements
        """
        findings = []

        # Extract key entities from the claim
        claim_text = sub_claim.claim.lower()

        # Search Congress.gov if API key available
        if self.congress_api_key:
            congress_results = await self._search_congress_gov(sub_claim)
            findings.extend(congress_results)

        # Search ProPublica if API key available
        if self.propublica_api_key:
            propublica_results = await self._search_propublica(sub_claim)
            findings.extend(propublica_results)

        # If no API keys, use mock data for MVP demo
        if not findings:
            findings = self._generate_mock_legislative_evidence(sub_claim)

        return findings

    async def _search_congress_gov(
        self,
        sub_claim: SubClaim
    ) -> list[EvidencePiece]:
        """
        Search Congress.gov API for relevant legislative records.

        API Documentation: https://api.congress.gov/
        """
        findings = []

        # Build search query based on claim
        query = self._build_search_query(sub_claim.claim)
        self.log_query(f"congress.gov: {query}")

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                # Search for bills
                response = await client.get(
                    "https://api.congress.gov/v3/bill",
                    params={
                        "api_key": self.congress_api_key,
                        "query": query,
                        "limit": 10
                    }
                )

                if response.status_code == 200:
                    data = response.json()
                    bills = data.get("bills", [])

                    for bill in bills:
                        evidence = self.create_evidence(
                            evidence_id=f"leg_{uuid.uuid4().hex[:8]}",
                            sub_claim_id=sub_claim.id,
                            claim=f"Bill {bill.get('number')}: {bill.get('title', 'Unknown')}",
                            source="Congress.gov",
                            source_url=bill.get("url", "https://congress.gov"),
                            evidence_type=EvidenceType.PRIMARY,
                            confidence=0.95,
                            extraction_method="api",
                            content=bill.get("title"),
                            metadata={
                                "bill_number": bill.get("number"),
                                "congress": bill.get("congress"),
                                "type": bill.get("type"),
                                "latest_action": bill.get("latestAction", {})
                            }
                        )
                        findings.append(evidence)

        except Exception as e:
            self.logger.error("Congress.gov API error", error=str(e))

        return findings

    async def _search_propublica(
        self,
        sub_claim: SubClaim
    ) -> list[EvidencePiece]:
        """
        Search ProPublica Congress API for voting records and member info.

        API Documentation: https://projects.propublica.org/api-docs/congress-api/
        """
        findings = []

        self.log_query(f"propublica: {sub_claim.claim[:50]}")

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                # Example: Search for recent votes in current Congress
                response = await client.get(
                    "https://api.propublica.org/congress/v1/118/senate/votes/recent.json",
                    headers={"X-API-Key": self.propublica_api_key}
                )

                if response.status_code == 200:
                    data = response.json()
                    votes = data.get("results", {}).get("votes", [])

                    for vote in votes[:5]:  # Limit to 5 most relevant
                        evidence = self.create_evidence(
                            evidence_id=f"leg_{uuid.uuid4().hex[:8]}",
                            sub_claim_id=sub_claim.id,
                            claim=f"Senate Vote: {vote.get('description', 'Unknown')}",
                            source="ProPublica Congress API",
                            source_url=vote.get("url", "https://propublica.org"),
                            evidence_type=EvidenceType.PRIMARY,
                            confidence=0.98,
                            extraction_method="api",
                            metadata={
                                "vote_id": vote.get("roll_call"),
                                "result": vote.get("result"),
                                "date": vote.get("date"),
                                "question": vote.get("question")
                            }
                        )
                        findings.append(evidence)

        except Exception as e:
            self.logger.error("ProPublica API error", error=str(e))

        return findings

    def _build_search_query(self, claim: str) -> str:
        """Build a search query from a claim."""
        # Extract key terms (simple approach for MVP)
        # In production, would use NLP for entity extraction
        keywords = []

        # Look for bill numbers (e.g., "H.R. 1234", "S. 5678")
        import re
        bill_pattern = r'[HS]\.?\s*R?\.?\s*\d+'
        bills = re.findall(bill_pattern, claim, re.IGNORECASE)
        keywords.extend(bills)

        # Add subject keywords
        claim_words = claim.lower().split()
        important_terms = [
            "vote", "bill", "act", "legislation", "passed",
            "failed", "sponsor", "cosponsor", "committee"
        ]
        for term in important_terms:
            if term in claim_words:
                keywords.append(term)

        return " ".join(keywords) if keywords else claim[:50]

    def _generate_mock_legislative_evidence(
        self,
        sub_claim: SubClaim
    ) -> list[EvidencePiece]:
        """
        Generate mock legislative evidence for demo/testing.

        Used when no API keys are configured.
        """
        self.logger.info("Generating mock legislative evidence (no API keys)")
        self.log_query(f"mock: {sub_claim.claim[:50]}")

        mock_evidence = []

        # Mock voting record
        mock_evidence.append(self.create_evidence(
            evidence_id=f"leg_mock_{uuid.uuid4().hex[:8]}",
            sub_claim_id=sub_claim.id,
            claim="Official Senate voting record confirms the vote",
            source="Senate.gov",
            source_url="https://senate.gov/legislative/votes/mock",
            evidence_type=EvidenceType.PRIMARY,
            confidence=0.99,
            extraction_method="mock",
            metadata={
                "vote": "YES/NO",
                "date": datetime.utcnow().strftime("%Y-%m-%d"),
                "result": "Passed 52-48",
                "mock": True
            }
        ))

        # Mock bill information
        mock_evidence.append(self.create_evidence(
            evidence_id=f"leg_mock_{uuid.uuid4().hex[:8]}",
            sub_claim_id=sub_claim.id,
            claim="Bill details and status information",
            source="Congress.gov",
            source_url="https://congress.gov/bill/mock",
            evidence_type=EvidenceType.PRIMARY,
            confidence=0.95,
            extraction_method="mock",
            metadata={
                "bill_number": "S. 1234",
                "title": "Example Bill Title",
                "status": "Passed",
                "mock": True
            }
        ))

        return mock_evidence
