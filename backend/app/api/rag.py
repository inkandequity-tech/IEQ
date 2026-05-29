"""
RAG Chat Endpoint — ask questions about uploaded documents.
Uses document retrieval + LLM context injection.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Optional

from app.core.registry import service_registry
from app.core.rag_service import rag_service
from app.db.database import get_db
from app.db.models import Document

router = APIRouter(tags=["rag"])


class RAGChatRequest(BaseModel):
    query: str
    model_key: str
    document_ids: Optional[list[int]] = None  # Filter to specific docs
    top_k: int = 3  # Number of chunks to retrieve


@router.post("/rag/chat")
async def rag_chat(
    req: RAGChatRequest, db: AsyncSession = Depends(get_db)
):
    """
    Chat with documents.
    Retrieves relevant chunks, injects as context, streams response.
    """
    connector = service_registry.get_connector("lmstudio")
    if not connector:
        raise HTTPException(503, "LM Studio not connected")

    # Retrieve context
    chunks = await rag_service.retrieve(req.query, top_k=req.top_k)
    if not chunks:
        context = "(No relevant documents found)"
    else:
        context = "\n\n".join(
            [f"[Chunk {i}] {chunk[0][:300]}..." for i, chunk in enumerate(chunks)]
        )

    # Build message with context
    message = f"""Answer based on the following document excerpts:

{context}

User question: {req.query}"""

    payload = {
        "model": req.model_key,
        "input": message,
    }

    return StreamingResponse(
        connector.chat_stream(payload),
        media_type="text/event-stream",
    )


@router.get("/rag/search")
async def rag_search(query: str, top_k: int = Query(5, le=10)):
    """
    Semantic search over all documents.
    Returns top matching chunks.
    """
    chunks = await rag_service.retrieve(query, top_k=top_k)
    return {
        "query": query,
        "results": [
            {
                "chunk_id": chunk[2],
                "text": chunk[0][:500],
                "similarity": float(chunk[1]),
            }
            for chunk in chunks
        ],
    }
