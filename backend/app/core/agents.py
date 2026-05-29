"""
Agent Framework — Multi-step task execution with state.
Agents are job types that orchestrate multiple subtasks.
"""

import json
import logging
from typing import Any, Dict, List
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import AsyncSessionLocal
from app.db.models import Job, JobStatus
from app.core.registry import service_registry
from app.core.rag_service import rag_service

logger = logging.getLogger(__name__)


class AgentState:
    """Agent execution state — passed between steps."""

    def __init__(self, job_id: int, initial_prompt: str):
        self.job_id = job_id
        self.prompt = initial_prompt
        self.steps: List[Dict[str, Any]] = []
        self.context: Dict[str, Any] = {}
        self.result = None

    def add_step(self, name: str, output: Any, metadata: Dict = None):
        """Record a step execution."""
        self.steps.append(
            {
                "step": name,
                "output": output,
                "metadata": metadata or {},
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    async def save(self):
        """Persist state to job result."""
        async with AsyncSessionLocal() as db:
            job = await db.get(Job, self.job_id)
            if job:
                job.metadata_json = json.dumps(
                    {
                        "steps": self.steps,
                        "context": self.context,
                    }
                )
                await db.commit()


class ResearchAgent:
    """
    Research agent — orchestrates document search + summarization.
    Flow: Query → Search docs → Summarize → Generate report
    """

    async def execute(self, job_id: int, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute research task."""
        state = AgentState(job_id, params["query"])
        connector = service_registry.get_connector("lmstudio")
        if not connector:
            raise RuntimeError("LM Studio not connected")

        try:
            # Step 1: Search documents
            logger.info(f"Agent {job_id}: Searching documents for '{params['query']}'")
            chunks = await rag_service.retrieve(params["query"], top_k=5)
            state.add_step(
                "search_documents",
                [
                    {"chunk": c[0][:200], "similarity": float(c[1])}
                    for c in chunks
                ],
            )

            # Step 2: Synthesize findings
            logger.info(f"Agent {job_id}: Synthesizing findings")
            context = "\n".join([c[0] for c in chunks])
            synthesis_prompt = f"""Based on these document excerpts:

{context}

Provide a concise analysis of: {params['query']}"""

            synthesis = await connector.chat(
                {"model": params.get("model_key", "qwen3-35b"), "input": synthesis_prompt}
            )
            state.add_step("synthesize", synthesis)

            # Step 3: Generate structured report
            logger.info(f"Agent {job_id}: Generating report")
            report_prompt = f"""Based on this analysis:

{synthesis}

Generate a structured JSON report with:
- summary (string)
- key_findings (list)
- sources (list)
- confidence (0-1)"""

            report_text = await connector.chat(
                {"model": params.get("model_key", "qwen3-35b"), "input": report_prompt}
            )

            # Parse JSON from response
            import re

            json_match = re.search(r"\{.*\}", report_text, re.DOTALL)
            report = (
                json.loads(json_match.group())
                if json_match
                else {"summary": report_text, "key_findings": [], "sources": []}
            )

            state.add_step("report", report)
            state.result = report

            await state.save()
            logger.info(f"Agent {job_id}: Complete")
            return report

        except Exception as e:
            logger.error(f"Agent {job_id} failed: {e}")
            raise


class DocumentAnalysisAgent:
    """
    Document analysis agent — extract insights from uploaded documents.
    Flow: Load doc → Analyze → Extract entities → Generate summary
    """

    async def execute(self, job_id: int, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute document analysis task."""
        state = AgentState(job_id, f"Analyze document {params.get('document_id')}")
        connector = service_registry.get_connector("lmstudio")
        if not connector:
            raise RuntimeError("LM Studio not connected")

        try:
            doc_id = params.get("document_id")
            analysis_type = params.get("type", "summary")  # summary, entities, qa

            async with AsyncSessionLocal() as db:
                from app.db.models import Document

                doc = await db.get(Document, doc_id)
                if not doc or not doc.chunks:
                    raise ValueError(f"Document {doc_id} not ready")

                # Step 1: Read document
                full_text = "\n".join([c.text for c in doc.chunks[:20]])  # First 20 chunks
                state.add_step("load_document", {"chunks": len(doc.chunks), "size": len(full_text)})

            # Step 2: Analyze
            analysis_prompt = f"""Analyze this document and provide {analysis_type}:

{full_text[:5000]}

Format as JSON."""

            analysis = await connector.chat(
                {
                    "model": params.get("model_key", "qwen3-35b"),
                    "input": analysis_prompt,
                }
            )
            state.add_step("analysis", analysis)

            # Step 3: Extract structured data
            logger.info(f"Agent {job_id}: Extracting structured data")
            extraction_prompt = f"""From this analysis:

{analysis}

Extract:
- Main topics (list)
- Key metrics (dict)
- Recommendations (list)

Return as JSON."""

            extraction = await connector.chat(
                {
                    "model": params.get("model_key", "qwen3-35b"),
                    "input": extraction_prompt,
                }
            )

            import re

            json_match = re.search(r"\{.*\}", extraction, re.DOTALL)
            extracted = json.loads(json_match.group()) if json_match else {}

            state.add_step("extraction", extracted)
            state.result = extracted

            await state.save()
            logger.info(f"Agent {job_id}: Complete")
            return extracted

        except Exception as e:
            logger.error(f"Agent {job_id} failed: {e}")
            raise


# Agent registry
AGENTS = {
    "research": ResearchAgent(),
    "document_analysis": DocumentAnalysisAgent(),
}


async def handle_agent_task(job_id: int, params: Dict[str, Any]) -> Dict[str, Any]:
    """Execute agent task from job queue."""
    agent_type = params.get("agent_type", "research")
    agent = AGENTS.get(agent_type)
    if not agent:
        raise ValueError(f"Unknown agent type: {agent_type}")

    return await agent.execute(job_id, params)
