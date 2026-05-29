"""
Agent Executor — autonomous multi-step task execution.
Agents use loop: think → act → observe → repeat until goal or max_steps.
"""

import json
import logging
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import AsyncSessionLocal
from app.db.models import Agent, AgentRun
from app.core.registry import service_registry
from app.core.rag_service import rag_service

logger = logging.getLogger(__name__)

MAX_STEPS_DEFAULT = 10


class AgentExecutor:
    async def run_agent(
        self, agent_id: int, user_goal: str
    ) -> int:
        """
        Execute agent for user goal.
        Returns agent_run_id.
        Execution happens async via job queue.
        """
        async with AsyncSessionLocal() as db:
            agent = await db.get(Agent, agent_id)
            if not agent:
                raise ValueError(f"Agent {agent_id} not found")

            run = AgentRun(
                agent_id=agent_id,
                user_goal=user_goal,
                status="running",
                max_steps=MAX_STEPS_DEFAULT,
            )
            db.add(run)
            await db.commit()
            await db.refresh(run)
            return run.id

    async def execute(self, run_id: int) -> dict:
        """
        Main execution loop.
        Runs in background worker.
        """
        async with AsyncSessionLocal() as db:
            run = await db.get(AgentRun, run_id)
            if not run:
                raise ValueError(f"AgentRun {run_id} not found")

            agent = await db.get(Agent, run.agent_id)
            connector = service_registry.get_connector("lmstudio")
            if not connector:
                raise RuntimeError("LM Studio not connected")

            log = []
            step = 0

            try:
                while step < run.max_steps:
                    step += 1

                    # LLM thinks about what to do next
                    thought = await self._think(
                        connector, agent, run.user_goal, log
                    )
                    log.append(f"Step {step} Thought: {thought}")

                    # Determine action + execute
                    action = self._parse_action(thought)
                    result = await self._execute_action(action, log)
                    log.append(f"Step {step} Result: {result}")

                    # Check if done
                    if action.get("action") == "finish":
                        run.final_result = json.dumps(action.get("result"))
                        run.status = "completed"
                        run.completed_at = datetime.now(timezone.utc)
                        run.steps = step
                        await db.commit()
                        logger.info(f"Agent run {run_id} completed in {step} steps")
                        return {"status": "completed", "steps": step}

                # Exceeded max steps
                run.status = "failed"
                run.final_result = json.dumps(
                    {"error": f"Max steps ({MAX_STEPS_DEFAULT}) exceeded"}
                )
                run.completed_at = datetime.now(timezone.utc)
                run.steps = step
                await db.commit()
                return {"status": "failed", "reason": "max_steps"}

            except Exception as e:
                logger.exception(f"Agent run {run_id} failed: {e}")
                run.status = "failed"
                run.final_result = json.dumps({"error": str(e)})
                run.completed_at = datetime.now(timezone.utc)
                run.steps = step
                await db.commit()
                raise

    async def _think(
        self, connector, agent: Agent, goal: str, log: list
    ) -> str:
        """LLM thinks about next step."""
        prompt = f"""{agent.system_prompt}

Goal: {goal}

Execution log:
{chr(10).join(log[-5:])}  # Last 5 steps for context

Respond with: Thought [action] where action is one of:
- search: <query> (semantic search documents)
- retrieve: <url> (fetch webpage)
- generate: <task> (ask LLM to do something)
- finish: <result> (task complete, return result)
"""
        payload = {"model": agent.model_key, "input": prompt}
        result = await connector.chat(payload)
        return result.get("response", "")

    def _parse_action(self, thought: str) -> dict:
        """Extract action from LLM response."""
        lines = thought.split("\n")
        for line in lines:
            if "search:" in line.lower():
                query = line.split("search:", 1)[1].strip()
                return {"action": "search", "query": query}
            elif "retrieve:" in line.lower():
                url = line.split("retrieve:", 1)[1].strip()
                return {"action": "retrieve", "url": url}
            elif "generate:" in line.lower():
                task = line.split("generate:", 1)[1].strip()
                return {"action": "generate", "task": task}
            elif "finish:" in line.lower():
                result = line.split("finish:", 1)[1].strip()
                return {"action": "finish", "result": result}

        # Default: finish
        return {"action": "finish", "result": thought}

    async def _execute_action(self, action: dict, log: list) -> str:
        """Execute the determined action."""
        action_type = action.get("action")

        if action_type == "search":
            query = action.get("query")
            chunks = await rag_service.retrieve(query, top_k=3)
            if chunks:
                return f"Found {len(chunks)} documents matching '{query}'"
            return "No documents found"

        elif action_type == "retrieve":
            url = action.get("url")
            # Stub — Phase 9 adds web retrieval
            return f"Web retrieval not yet implemented for {url}"

        elif action_type == "generate":
            task = action.get("task")
            # Delegate back to LLM
            connector = service_registry.get_connector("lmstudio")
            payload = {"model": "qwen3-35b", "input": task}
            result = await connector.chat(payload)
            return result.get("response", "")

        else:
            return "Unknown action"


executor = AgentExecutor()
