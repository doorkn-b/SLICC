"""
Agent Orchestrator

Coordinates multiple evidence-gathering agents, running them in parallel
and aggregating their results.
"""

import asyncio
from typing import Optional
import structlog

from backend.api.models import (
    ClaimDecomposition,
    AgentResult,
    AgentType,
)
from backend.agents.legislative import LegislativeAgent
from backend.agents.media import MediaAgent
from backend.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


class AgentOrchestrator:
    """
    Orchestrates evidence gathering across multiple specialized agents.

    Responsibilities:
    - Route sub-claims to appropriate agents
    - Execute agents in parallel
    - Handle timeouts and retries
    - Aggregate and deduplicate results
    """

    def __init__(self):
        # Initialize available agents
        self.agents = {
            AgentType.LEGISLATIVE: LegislativeAgent(),
            AgentType.MEDIA: MediaAgent(),
            # Future agents:
            # AgentType.SOCIAL_MEDIA: SocialMediaAgent(),
            # AgentType.VIDEO_AUDIO: VideoAudioAgent(),
            # AgentType.ECONOMIC_DATA: EconomicDataAgent(),
            # AgentType.ACADEMIC: AcademicAgent(),
        }

        self.logger = logger.bind(component="orchestrator")

    async def gather_evidence(
        self,
        decomposition: ClaimDecomposition,
        agents: list[str] = ["auto"],
        settings: Optional[dict] = None
    ) -> list[AgentResult]:
        """
        Gather evidence for all sub-claims using appropriate agents.

        Args:
            decomposition: The parsed claim with sub-claims
            agents: List of agent types to use, or ["auto"] for automatic selection
            settings: Optional settings for evidence gathering

        Returns:
            List of AgentResult objects from all agents
        """
        self.logger.info(
            "Starting evidence gathering",
            sub_claims=len(decomposition.sub_claims),
            agents=agents
        )

        # Determine which agents to use
        if agents == ["auto"]:
            selected_agents = self._auto_select_agents(decomposition)
        else:
            selected_agents = [
                AgentType(a) for a in agents
                if a in [at.value for at in AgentType]
            ]

        self.logger.info(
            "Selected agents",
            agents=[a.value for a in selected_agents]
        )

        # Create tasks for each sub-claim and agent combination
        tasks = []

        for sub_claim in decomposition.sub_claims:
            # Determine which agents are needed for this sub-claim
            required_agents = self._get_required_agents(sub_claim, selected_agents)

            for agent_type in required_agents:
                if agent_type in self.agents:
                    agent = self.agents[agent_type]
                    task = asyncio.create_task(
                        agent.execute(sub_claim, settings),
                        name=f"{agent_type.value}_{sub_claim.id}"
                    )
                    tasks.append(task)

        # Execute all tasks in parallel
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Filter out exceptions and convert to list
            agent_results = []
            for result in results:
                if isinstance(result, AgentResult):
                    agent_results.append(result)
                elif isinstance(result, Exception):
                    self.logger.error("Agent task failed", error=str(result))

            # Deduplicate evidence across agents
            agent_results = self._deduplicate_evidence(agent_results)

            self.logger.info(
                "Evidence gathering complete",
                total_results=len(agent_results),
                total_evidence=sum(len(r.findings) for r in agent_results)
            )

            return agent_results

        return []

    def _auto_select_agents(
        self,
        decomposition: ClaimDecomposition
    ) -> list[AgentType]:
        """
        Automatically select agents based on claim type and sub-claims.
        """
        selected = set()

        # Always include these for comprehensive coverage
        selected.add(AgentType.MEDIA)

        # Add based on claim type
        claim_type_agents = {
            "legislative_action": [AgentType.LEGISLATIVE],
            "voting_record": [AgentType.LEGISLATIVE],
            "policy_position": [AgentType.LEGISLATIVE, AgentType.MEDIA],
            "factual_statement": [AgentType.MEDIA],
            "economic_claim": [AgentType.MEDIA],  # Add ECONOMIC_DATA when available
            "quote_verification": [AgentType.MEDIA],  # Add SOCIAL_MEDIA when available
            "historical_claim": [AgentType.MEDIA],
            "subjective_assessment": [AgentType.MEDIA],
        }

        claim_agents = claim_type_agents.get(decomposition.claim_type.value, [])
        selected.update(claim_agents)

        # Add agents required by sub-claims
        for sub_claim in decomposition.sub_claims:
            for agent_name in sub_claim.required_agents:
                try:
                    agent_type = AgentType(agent_name)
                    if agent_type in self.agents:
                        selected.add(agent_type)
                except ValueError:
                    pass

        return list(selected)

    def _get_required_agents(
        self,
        sub_claim,
        selected_agents: list[AgentType]
    ) -> list[AgentType]:
        """
        Determine which agents are required for a specific sub-claim.
        """
        required = []

        # Check sub-claim's required agents
        for agent_name in sub_claim.required_agents:
            try:
                agent_type = AgentType(agent_name)
                if agent_type in selected_agents and agent_type in self.agents:
                    required.append(agent_type)
            except ValueError:
                pass

        # If no specific agents required, use all selected
        if not required:
            required = [a for a in selected_agents if a in self.agents]

        return required

    def _deduplicate_evidence(
        self,
        results: list[AgentResult]
    ) -> list[AgentResult]:
        """
        Remove duplicate evidence pieces across agent results.

        Deduplication is based on evidence hash.
        """
        seen_hashes = set()
        deduplicated_results = []

        for result in results:
            unique_findings = []

            for evidence in result.findings:
                if evidence.hash not in seen_hashes:
                    seen_hashes.add(evidence.hash)
                    unique_findings.append(evidence)

            # Create new result with deduplicated findings
            deduplicated_result = AgentResult(
                agent_type=result.agent_type,
                sub_claim_id=result.sub_claim_id,
                findings=unique_findings,
                cross_references=result.cross_references,
                search_queries=result.search_queries,
                execution_time=result.execution_time,
                status=result.status,
                error_message=result.error_message
            )
            deduplicated_results.append(deduplicated_result)

        return deduplicated_results
