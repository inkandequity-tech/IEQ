"""
IEQ API Gateway.
All client requests enter here. Routes to connectors.
Clients speak IEQ's schema — never LM Studio's or SwarmUI's directly.

Constraints locked for Phase 3:
- Streaming is first-class
- Cancellation infrastructure in place
- Model snapshots stored for reproducibility
- Provider-agnostic contracts
"""

import json
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional

from app.core.registry import service_registry
from app.core.capability_registry import capability_registry
from app.db.database import get_db
from app.db.models import Conversation, Message, Generation, ActivityEvent
from app.api.activity import log_event

router = APIRouter(tags=["gateway"])


# ── Chat ──────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    model_key: str
    message: str
    conversation_id: Optional[int] = None
    temperature: float = 0.7
    stream: bool = True


@router.post("/chat")
async def chat(req: ChatRequest, db: AsyncSession = Depends(get_db)):
    connector = service_registry.get_connector("lmstudio")
    if not connector:
        raise HTTPException(503, "LM Studio not connected")

    # Get model snapshot from capability registry
    registry = capability_registry.get("lmstudio")
    if not registry:
        raise HTTPException(503, "LM Studio not in registry")
    
    model_info = next((m for m in registry.models if m.key == req.model_key), None)
    if not model_info:
        raise HTTPException(404, "Model not found")

    # Persist or find conversation
    if req.conversation_id:
        conv = await db.get(Conversation, req.conversation_id)
        if not conv:
            raise HTTPException(404, "Conversation not found")
    else:
        conv = Conversation(
            title=req.message[:60],
            connector_id="lmstudio",
            model_key=req.model_key,
        )
        db.add(conv)
        await db.flush()

    # Store model snapshot — provider-agnostic
    model_snapshot = {
        "connector": "lmstudio",
        "model": req.model_key,
        "temperature": req.temperature,
        "context_length": model_info.capabilities.get("max_context", 0),
    }

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=req.message,
        model_snapshot=json.dumps(model_snapshot),
    )
    db.add(user_msg)
    await db.commit()

    await log_event(
        db, "chat_message", f"Chat: {req.message[:60]}",
        connector_id="lmstudio", ref_id=conv.id, ref_type="conversation"
    )

    payload = {
        "model": req.model_key,
        "input": req.message,
    }

    if req.stream:
        return StreamingResponse(
            connector.chat_stream(payload),
            media_type="text/event-stream",
        )
    else:
        result = await connector.chat(payload)
        return result


# ── Conversations ─────────────────────────────────────────────────

@router.get("/conversations")
async def list_conversations(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Conversation).order_by(Conversation.updated_at.desc())
    )
    convs = result.scalars().all()
    return {
        "conversations": [
            {
                "id": c.id,
                "title": c.title,
                "connector_id": c.connector_id,
                "model_key": c.model_key,
                "created_at": c.created_at.isoformat(),
                "updated_at": c.updated_at.isoformat(),
            }
            for c in convs
        ]
    }


@router.get("/conversations/{id}")
async def get_conversation(id: int, db: AsyncSession = Depends(get_db)):
    conv = await db.get(Conversation, id)
    if not conv:
        raise HTTPException(404, "Conversation not found")
    
    return {
        "id": conv.id,
        "title": conv.title,
        "connector_id": conv.connector_id,
        "model_key": conv.model_key,
        "created_at": conv.created_at.isoformat(),
        "updated_at": conv.updated_at.isoformat(),
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "model_snapshot": json.loads(m.model_snapshot) if m.model_snapshot else None,
                "created_at": m.created_at.isoformat(),
            }
            for m in conv.messages
        ]
    }


class CreateConversationRequest(BaseModel):
    title: str
    connector_id: str
    model_key: str


@router.post("/conversations")
async def create_conversation(req: CreateConversationRequest, db: AsyncSession = Depends(get_db)):
    conv = Conversation(
        title=req.title,
        connector_id=req.connector_id,
        model_key=req.model_key,
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return {
        "id": conv.id,
        "title": conv.title,
        "connector_id": conv.connector_id,
        "model_key": conv.model_key,
        "created_at": conv.created_at.isoformat(),
        "updated_at": conv.updated_at.isoformat(),
    }


@router.delete("/conversations/{id}")
async def delete_conversation(id: int, db: AsyncSession = Depends(get_db)):
    conv = await db.get(Conversation, id)
    if not conv:
        raise HTTPException(404, "Conversation not found")
    await db.delete(conv)
    await db.commit()
    return {"status": "deleted"}


# ── Generate ──────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    model_key: str
    prompt: str
    negative_prompt: Optional[str] = ""
    width: int = 1024
    height: int = 1024
    steps: int = 20
    seed: int = -1
    loras: Optional[str] = None


@router.post("/generate")
async def generate(req: GenerateRequest, db: AsyncSession = Depends(get_db)):
    connector = service_registry.get_connector("swarmui")
    if not connector:
        raise HTTPException(503, "SwarmUI not connected")

    payload = {
        "model":          req.model_key,
        "prompt":         req.prompt,
        "negativeprompt": req.negative_prompt or "",
        "width":          req.width,
        "height":         req.height,
        "steps":          req.steps,
        "seed":           req.seed,
    }
    if req.loras:
        payload["loras"] = req.loras

    # Create generation record with queued status
    gen = Generation(
        connector_id="swarmui",
        model_key=req.model_key,
        prompt=req.prompt,
        negative=req.negative_prompt,
        width=req.width,
        height=req.height,
        steps=req.steps,
        seed=req.seed,
        status="queued",
    )
    db.add(gen)
    await db.commit()
    await db.refresh(gen)

    # Launch generation asynchronously
    import asyncio
    asyncio.create_task(_do_generate(gen.id, payload, connector, db))

    await log_event(
        db, "image_generated", f"Generating: {req.prompt[:60]}",
        connector_id="swarmui", ref_id=gen.id, ref_type="generation"
    )

    return {
        "generation_id": gen.id,
        "status": "queued",
    }


async def _do_generate(gen_id: int, payload: dict, connector, db):
    """Background task: execute generation, update status."""
    gen = await db.get(Generation, gen_id)
    if not gen:
        return

    try:
        gen.status = "running"
        await db.commit()

        result = await connector.generate(payload)
        if "error" in result:
            gen.status = "failed"
            gen.error_message = result["error"]
            await db.commit()
            return

        image_paths = result.get("images", [])
        gen.image_path = image_paths[0] if image_paths else None
        gen.status = "completed"
        await db.commit()
    except Exception as e:
        gen.status = "failed"
        gen.error_message = str(e)
        await db.commit()


@router.get("/generate/{id}")
async def get_generation(id: int, db: AsyncSession = Depends(get_db)):
    gen = await db.get(Generation, id)
    if not gen:
        raise HTTPException(404, "Generation not found")
    return {
        "id": gen.id,
        "connector_id": gen.connector_id,
        "model_key": gen.model_key,
        "prompt": gen.prompt,
        "status": gen.status,
        "image_path": f"/ieq/images/{gen.id}" if gen.image_path else None,
        "error_message": gen.error_message,
        "created_at": gen.created_at.isoformat(),
        "updated_at": gen.updated_at.isoformat(),
    }


@router.post("/generate/{id}/cancel")
async def cancel_generation(id: int, db: AsyncSession = Depends(get_db)):
    gen = await db.get(Generation, id)
    if not gen:
        raise HTTPException(404, "Generation not found")
    if gen.status in ("completed", "cancelled", "failed"):
        raise HTTPException(400, "Cannot cancel generation in terminal state")
    gen.status = "cancelled"
    await db.commit()
    return {"status": "cancelled"}


@router.get("/images/{generation_id}")
async def get_image(generation_id: int, db: AsyncSession = Depends(get_db)):
    """Proxy image from SwarmUI. Client never sees SwarmUI URL."""
    import httpx
    gen = await db.get(Generation, generation_id)
    if not gen or not gen.image_path:
        raise HTTPException(404, "Image not found")

    connector = service_registry.get_connector("swarmui")
    if not connector:
        raise HTTPException(503, "SwarmUI not connected")

    url = await connector.get_image_url(gen.image_path)
    async with httpx.AsyncClient() as client:
        r = await client.get(url)
        r.raise_for_status()

    return StreamingResponse(
        iter([r.content]),
        media_type=r.headers.get("content-type", "image/png"),
    )


# ── Queue status ──────────────────────────────────────────────────

@router.get("/queue")
async def queue_status():
    connector = service_registry.get_connector("swarmui")
    if not connector:
        raise HTTPException(503, "SwarmUI not connected")
    return await connector.get_status()
