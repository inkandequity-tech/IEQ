"""
Extended worker handlers for document processing + RAG.
"""

import json
import logging
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import AsyncSessionLocal
from app.db.models import Document, DocumentChunk, JobStatus
from app.core.document_processor import processor
from app.core.rag_service import rag_service

logger = logging.getLogger(__name__)


async def handle_pdf_processing(job_id: int, params: dict) -> dict:
    """Process PDF document — extract, chunk, embed."""
    doc_id = params["document_id"]
    filename = params["filename"]
    file_type = params["file_type"]
    file_bytes = bytes.fromhex(params["file_bytes"])

    async with AsyncSessionLocal() as db:
        doc = await db.get(Document, doc_id)
        if not doc:
            raise ValueError(f"Document {doc_id} not found")

        try:
            # Process
            chunks, embeddings = await processor.process_document(
                file_bytes, filename, file_type
            )

            # Store chunks
            for i, (chunk_text, embedding) in enumerate(zip(chunks, embeddings)):
                doc_chunk = DocumentChunk(
                    document_id=doc_id,
                    chunk_index=i,
                    text=chunk_text,
                    embedding=json.dumps(embedding),
                    tokens=len(chunk_text.split()),
                )
                db.add(doc_chunk)

            # Mark as ready
            doc.status = "ready"
            doc.processed_at = datetime.now(timezone.utc)
            await db.commit()

            logger.info(f"Document {doc_id} processed: {len(chunks)} chunks")
            return {
                "document_id": doc_id,
                "chunks": len(chunks),
                "status": "ready",
            }
        except Exception as e:
            doc.status = "failed"
            await db.commit()
            logger.error(f"Document {doc_id} processing failed: {e}")
            raise


async def handle_document_summarize(job_id: int, params: dict) -> dict:
    """Summarize document using LLM."""
    # Stub for Phase 7
    return {
        "status": "not_implemented",
        "message": "Document summarization in Phase 7",
    }


# Add to execute_job dispatcher
HANDLERS = {
    "pdf_processing": handle_pdf_processing,
    "document_summarize": handle_document_summarize,
    "image_generation": None,  # Existing
    "chat": None,  # Existing
}
