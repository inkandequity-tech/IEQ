"""
RAG Retrieval Service.
Semantic search over document chunks using embeddings.
Works with SQLite (simple comparison) or PostgreSQL (pgvector for speed).
"""

import json
import logging
import numpy as np
from typing import List, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import DocumentChunk
from app.db.database import AsyncSessionLocal
from app.core.document_processor import processor

logger = logging.getLogger(__name__)


class RAGService:
    async def retrieve(
        self, query: str, top_k: int = 5
    ) -> List[Tuple[str, float, int]]:
        """
        Retrieve top_k most relevant chunks for a query.
        Returns: [(chunk_text, similarity_score, chunk_id), ...]
        """
        # Embed query
        query_embedding = processor.embed_text(query)
        query_embedding_np = np.array(query_embedding)

        async with AsyncSessionLocal() as db:
            # Get all chunks with embeddings
            result = await db.execute(
                select(DocumentChunk).where(DocumentChunk.embedding.isnot(None))
            )
            chunks = result.scalars().all()

            if not chunks:
                return []

            # Compute cosine similarity
            similarities = []
            for chunk in chunks:
                if not chunk.embedding:
                    continue
                chunk_embedding_np = np.array(json.loads(chunk.embedding))
                # Cosine similarity
                similarity = np.dot(query_embedding_np, chunk_embedding_np) / (
                    np.linalg.norm(query_embedding_np)
                    * np.linalg.norm(chunk_embedding_np)
                    + 1e-8
                )
                similarities.append((chunk.text, similarity, chunk.id))

        # Sort by similarity, return top_k
        similarities.sort(key=lambda x: x[1], reverse=True)
        return similarities[:top_k]

    async def chat_with_documents(
        self, query: str, model_key: str, connector
    ) -> str:
        """
        Retrieve relevant chunks + send to LLM with context.
        Returns LLM response.
        """
        # Retrieve context
        chunks = await self.retrieve(query, top_k=3)
        if not chunks:
            context = "(No relevant documents found)"
        else:
            context = "\n\n".join([f"[Doc {i}] {chunk[0]}" for i, chunk in enumerate(chunks)])

        # Build prompt with context
        system_prompt = f"""You are a helpful assistant with access to the following documents:

{context}

Use the documents above to answer the user's question. If the answer is not in the documents, say so."""

        # Call LLM
        payload = {
            "model": model_key,
            "input": query,
        }

        result = await connector.chat(payload)
        return result


rag_service = RAGService()
