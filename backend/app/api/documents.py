"""
Documents API — upload documents for RAG.
Processing done async via job queue.
"""

import logging
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.database import get_db
from app.db.models import Document
from app.core.job_queue import job_queue
from app.core.config import settings
from app.db.models import JobType

router = APIRouter(tags=["documents"])

logger = logging.getLogger(__name__)

ALLOWED_TYPES = {"pdf", "docx", "txt"}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB


@router.post("/documents/upload")
async def upload_document(
    file: UploadFile, db: AsyncSession = Depends(get_db)
):
    """
    Upload document for RAG processing.
    Processing happens async via job queue.
    """
    # Validate
    if not file.filename:
        raise HTTPException(400, "Filename required")

    file_ext = file.filename.rsplit(".", 1)[-1].lower()
    if file_ext not in ALLOWED_TYPES:
        raise HTTPException(400, f"Allowed types: {ALLOWED_TYPES}")

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(400, f"File too large (max {MAX_FILE_SIZE} bytes)")

    # Store document record
    doc = Document(
        filename=file.filename,
        file_type=file_ext,
        file_path=f"memory://{file.filename}",  # Simplified: store in memory for now
        file_size=len(content),
        status="uploaded",
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # Queue processing job
    job_id = await job_queue.submit_job(
        JobType.PDF_PROCESSING if file_ext == "pdf" else JobType.DOCUMENT_SUMMARIZE,
        {
            "document_id": doc.id,
            "filename": file.filename,
            "file_type": file_ext,
            "file_bytes": content.hex(),  # Store as hex for JSON serialization
        },
    )

    logger.info(f"Document {doc.id} uploaded, processing job {job_id}")

    return {
        "document_id": doc.id,
        "filename": file.filename,
        "job_id": job_id,
        "status": "processing",
    }


@router.get("/documents")
async def list_documents(db: AsyncSession = Depends(get_db)):
    """List all uploaded documents."""
    result = await db.execute(select(Document).order_by(Document.created_at.desc()))
    docs = result.scalars().all()
    return {
        "documents": [
            {
                "id": d.id,
                "filename": d.filename,
                "file_type": d.file_type,
                "status": d.status,
                "chunks": len(d.chunks),
                "created_at": d.created_at.isoformat(),
            }
            for d in docs
        ]
    }


@router.get("/documents/{doc_id}")
async def get_document(doc_id: int, db: AsyncSession = Depends(get_db)):
    """Get document details + chunks."""
    doc = await db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Document not found")

    return {
        "id": doc.id,
        "filename": doc.filename,
        "file_type": doc.file_type,
        "status": doc.status,
        "file_size": doc.file_size,
        "created_at": doc.created_at.isoformat(),
        "processed_at": doc.processed_at.isoformat() if doc.processed_at else None,
        "chunks": [
            {
                "id": c.id,
                "index": c.chunk_index,
                "text": c.text[:200] + "..." if len(c.text) > 200 else c.text,
                "tokens": c.tokens,
            }
            for c in doc.chunks
        ],
    }


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: int, db: AsyncSession = Depends(get_db)):
    """Delete document and all its chunks."""
    doc = await db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Document not found")

    await db.delete(doc)
    await db.commit()
    logger.info(f"Document {doc_id} deleted")
    return {"status": "deleted"}
