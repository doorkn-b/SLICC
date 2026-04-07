"""
Claim Parser - Decomposes natural language claims into structured verification plans.

Uses free models (Groq/Gemini) for reasoning and claim analysis.
"""

import json
from typing import Optional
import httpx
import structlog

from backend.config import get_settings
from backend.api.models import (
    ClaimDecomposition,
    ClaimType,
    ClaimComplexity,
    SubClaim,
    VerificationType,
    TemporalConstraints,
    AmbiguityItem,
)

logger = structlog.get_logger()
settings = get_settings()


CLAIM_PARSER_PROMPT = """You are an expert political analyst tasked with decomposing a user's claim into verifiable sub-claims.

Analyze the following claim and produce a structured verification plan.

CLAIM: "{claim}"

Your task:
1. Identify the claim type (legislative_action, voting_record, policy_position, factual_statement, economic_claim, quote_verification, historical_claim, subjective_assessment)
2. Determine complexity (simple: 1-2 sub-claims, medium: 3-5, complex: 6-10, very_complex: 10+)
3. Break down into specific, falsifiable sub-claims
4. Identify which agents are needed for each sub-claim
5. Note any temporal constraints
6. Flag any ambiguities that need clarification

Agents available:
- legislative: Voting records, bill sponsorship, committee membership
- media: News coverage, fact-checks, reporting
- social_media: Official statements, tweets, posts
- video_audio: Speeches, interviews, debates
- economic_data: Statistics, budget data
- academic: Research papers, policy studies

Respond with valid JSON in this exact format:
{{
  "claim_type": "legislative_action|voting_record|policy_position|factual_statement|economic_claim|quote_verification|historical_claim|subjective_assessment",
  "complexity": "simple|medium|complex|very_complex",
  "sub_claims": [
    {{
      "id": "sc_1",
      "claim": "Specific sub-claim text",
      "verification_type": "legislative_record|bill_analysis|voting_record|media_coverage|social_media|economic_data|video_audio|academic_research",
      "specificity": "low|medium|high",
      "required_agents": ["legislative", "media"]
    }}
  ],
  "temporal_constraints": {{
    "start_date": null,
    "end_date": null,
    "implied_timeframe": "recent|historical|specific"
  }},
  "complexity_score": 1-10,
  "estimated_analysis_time": "1-2 minutes",
  "needs_clarification": false,
  "ambiguities": []
}}

If the claim is ambiguous and needs clarification before proceeding, set needs_clarification to true and populate ambiguities:
{{
  "needs_clarification": true,
  "ambiguities": [
    {{
      "type": "temporal|scope|entity|metric",
      "question": "Which time period are you interested in?",
      "options": ["Current term", "Entire career", "Last 5 years"]
    }}
  ]
}}

IMPORTANT: Only return valid JSON, no other text."""


class ClaimParser:
    """Parses and decomposes political claims into verifiable sub-claims."""

    def __init__(self):
        # Try to use free models in order of preference
        self.use_groq = bool(settings.groq_api_key)
        self.use_gemini = bool(settings.google_api_key)

        if not self.use_groq and not self.use_gemini:
            logger.warning("No free API keys configured - using mock parser")

    async def parse(
        self,
        claim: str,
        clarifications: Optional[dict[str, str]] = None,
        mode: str = "verified"
    ) -> ClaimDecomposition:
        """
        Parse a claim and return a structured decomposition.

        Args:
            claim: The user's natural language claim to analyze
            clarifications: Optional clarification answers for ambiguity resolution
            mode: quick_check, verified, or deep_analysis

        Returns:
            ClaimDecomposition with sub-claims and verification plan
        """
        logger.info("Parsing claim", claim_length=len(claim))

        if not self.use_groq and not self.use_gemini:
            logger.info("Using mock parser (no API keys)")
            return self._mock_parse(claim, clarifications=clarifications, mode=mode)

        try:
            claim_for_parse = self._apply_clarifications_to_claim(claim, clarifications)

            # Try Groq first (faster and more generous free tier)
            if self.use_groq:
                response_text = await self._parse_with_groq(claim_for_parse)
            elif self.use_gemini:
                response_text = await self._parse_with_gemini(claim_for_parse)
            else:
                return self._mock_parse(claim, clarifications=clarifications, mode=mode)

            # Extract JSON from response
            if "```json" in response_text:
                start = response_text.find("```json") + 7
                end = response_text.find("```", start)
                response_text = response_text[start:end].strip()
            elif "```" in response_text:
                start = response_text.find("```") + 3
                end = response_text.find("```", start)
                response_text = response_text[start:end].strip()

            parsed = json.loads(response_text)
            decomposition = self._build_decomposition(claim, parsed)
            if clarifications and decomposition.needs_clarification:
                decomposition.needs_clarification = False
                decomposition.ambiguities = []
            return decomposition

        except json.JSONDecodeError as e:
            logger.error("Failed to parse claim response as JSON", error=str(e))
            return self._mock_parse(claim, clarifications=clarifications, mode=mode)
        except Exception as e:
            logger.error("Claim parsing failed", error=str(e))
            return self._mock_parse(claim, clarifications=clarifications, mode=mode)

    async def _parse_with_groq(self, claim: str) -> str:
        """Parse claim using Groq API (Llama)."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "llama-3.3-70b-versatile",
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are an expert political analyst. Respond only with valid JSON."
                        },
                        {
                            "role": "user",
                            "content": CLAIM_PARSER_PROMPT.format(claim=claim)
                        }
                    ],
                    "temperature": 0.3,
                    "max_tokens": 2000,
                }
            )
            response.raise_for_status()
            result = response.json()
            return result["choices"][0]["message"]["content"]

    async def _parse_with_gemini(self, claim: str) -> str:
        """Parse claim using Google Gemini API."""
        import google.generativeai as genai

        genai.configure(api_key=settings.google_api_key)
        model = genai.GenerativeModel("gemini-1.5-pro")

        response = await model.generate_content_async(
            CLAIM_PARSER_PROMPT.format(claim=claim),
            generation_config={
                "temperature": 0.3,
                "max_output_tokens": 2000,
            }
        )

        return response.text

    def _build_decomposition(self, original_claim: str, parsed: dict) -> ClaimDecomposition:
        """Build ClaimDecomposition from parsed JSON."""

        sub_claims = [
            SubClaim(
                id=sc["id"],
                claim=sc["claim"],
                verification_type=VerificationType(sc["verification_type"]),
                specificity=sc["specificity"],
                required_agents=sc.get("required_agents", [])
            )
            for sc in parsed.get("sub_claims", [])
        ]

        temporal = parsed.get("temporal_constraints", {})
        temporal_constraints = TemporalConstraints(
            start_date=temporal.get("start_date"),
            end_date=temporal.get("end_date"),
            implied_timeframe=temporal.get("implied_timeframe", "recent")
        )

        ambiguities = [
            AmbiguityItem(
                type=a["type"],
                question=a["question"],
                options=a["options"]
            )
            for a in parsed.get("ambiguities", [])
        ]

        return ClaimDecomposition(
            original_claim=original_claim,
            claim_type=ClaimType(parsed["claim_type"]),
            complexity=ClaimComplexity(parsed["complexity"]),
            sub_claims=sub_claims,
            temporal_constraints=temporal_constraints,
            complexity_score=parsed.get("complexity_score", 3),
            estimated_analysis_time=parsed.get("estimated_analysis_time", "2-4 minutes"),
            needs_clarification=parsed.get("needs_clarification", False),
            ambiguities=ambiguities
        )

    def _mock_parse(
        self,
        claim: str,
        clarifications: Optional[dict[str, str]] = None,
        mode: str = "verified"
    ) -> ClaimDecomposition:
        """Return a mock decomposition for testing without API."""

        # Simple heuristic-based parsing for demo purposes
        claim_lower = claim.lower()
        ambiguities = self._detect_mock_ambiguities(claim)

        if ambiguities and not clarifications:
            return ClaimDecomposition(
                original_claim=claim,
                claim_type=ClaimType.FACTUAL_STATEMENT,
                complexity=ClaimComplexity.SIMPLE,
                sub_claims=[],
                temporal_constraints=TemporalConstraints(implied_timeframe="recent"),
                complexity_score=2,
                estimated_analysis_time="1-2 minutes",
                needs_clarification=True,
                ambiguities=ambiguities
            )

        effective_claim = self._apply_clarifications_to_claim(claim, clarifications)
        claim_lower = effective_claim.lower()

        # Detect claim type
        if "vote" in claim_lower or "voted" in claim_lower:
            claim_type = ClaimType.VOTING_RECORD
            verification_type = VerificationType.VOTING_RECORD
            agents = ["legislative", "media"]
        elif "bill" in claim_lower or "legislation" in claim_lower:
            claim_type = ClaimType.LEGISLATIVE_ACTION
            verification_type = VerificationType.LEGISLATIVE_RECORD
            agents = ["legislative", "media"]
        elif "said" in claim_lower or "quote" in claim_lower or "statement" in claim_lower:
            claim_type = ClaimType.QUOTE_VERIFICATION
            verification_type = VerificationType.SOCIAL_MEDIA
            agents = ["social_media", "media", "video_audio"]
        elif "economy" in claim_lower or "inflation" in claim_lower or "unemployment" in claim_lower:
            claim_type = ClaimType.ECONOMIC_CLAIM
            verification_type = VerificationType.ECONOMIC_DATA
            agents = ["economic_data", "media"]
        else:
            claim_type = ClaimType.FACTUAL_STATEMENT
            verification_type = VerificationType.MEDIA_COVERAGE
            agents = ["media", "legislative"]

        sub_claims = [
            SubClaim(
                id="sc_1",
                claim=f"Primary verification: {effective_claim}",
                verification_type=verification_type,
                specificity="high",
                required_agents=agents[:2]
            ),
            SubClaim(
                id="sc_2",
                claim=f"Cross-reference verification: {effective_claim}",
                verification_type=VerificationType.MEDIA_COVERAGE,
                specificity="medium",
                required_agents=["media"]
            )
        ]

        return ClaimDecomposition(
            original_claim=claim,
            claim_type=claim_type,
            complexity=ClaimComplexity.SIMPLE,
            sub_claims=sub_claims,
            temporal_constraints=TemporalConstraints(implied_timeframe="recent"),
            complexity_score=3,
            estimated_analysis_time="2-4 minutes",
            needs_clarification=False,
            ambiguities=[]
        )

    def suggest_alternative_interpretations(self, claim: str) -> list[AmbiguityItem]:
        """Return interpretation dimensions that could materially change a verdict."""
        return self._detect_mock_ambiguities(claim)

    def _apply_clarifications_to_claim(
        self,
        claim: str,
        clarifications: Optional[dict[str, str]]
    ) -> str:
        """Append clarification choices to the claim so downstream components use them."""
        if not clarifications:
            return claim

        details = []
        for key, value in clarifications.items():
            normalized_key = key.replace("_", " ")
            details.append(f"{normalized_key}: {value}")

        return f"{claim}\n\nClarifications:\n- " + "\n- ".join(details)

    def _detect_mock_ambiguities(self, claim: str) -> list[AmbiguityItem]:
        """Heuristic ambiguity detection for offline/mock mode."""
        claim_lower = claim.lower()
        ambiguities: list[AmbiguityItem] = []

        if "approval rating" in claim_lower:
            ambiguities.append(
                AmbiguityItem(
                    type="temporal",
                    question="Which time period are you interested in?",
                    options=[
                        "Current rating (latest polling average)",
                        "Average since inauguration",
                        "Specific date/range"
                    ]
                )
            )
            ambiguities.append(
                AmbiguityItem(
                    type="metric",
                    question="Which approval metric should be used?",
                    options=[
                        "Overall national approval",
                        "Issue-specific approval",
                        "Demographic-specific approval"
                    ]
                )
            )

        if "gas price" in claim_lower or "gas prices" in claim_lower:
            ambiguities.append(
                AmbiguityItem(
                    type="temporal",
                    question="What comparison period should be used for gas prices?",
                    options=[
                        "From inauguration to now",
                        "Year-over-year national average",
                        "Specific event window"
                    ]
                )
            )
            ambiguities.append(
                AmbiguityItem(
                    type="metric",
                    question="Which price metric should be used?",
                    options=[
                        "US national average retail gas price",
                        "State-level average prices",
                        "Inflation-adjusted gasoline prices"
                    ]
                )
            )

        if "good on" in claim_lower or "effective" in claim_lower:
            ambiguities.append(
                AmbiguityItem(
                    type="scope",
                    question="How should effectiveness be assessed?",
                    options=[
                        "Use common economic indicators",
                        "Use policy outcomes over full term",
                        "Use short-term trend after key policy"
                    ]
                )
            )

        # Deduplicate by question text
        deduped = []
        seen_questions = set()
        for item in ambiguities:
            if item.question not in seen_questions:
                seen_questions.add(item.question)
                deduped.append(item)

        return deduped
