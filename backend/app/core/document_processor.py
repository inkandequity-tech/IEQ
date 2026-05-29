"""
Document processing service.
Handles PDF, DOCX, TXT — chunks and embeds via background job.
Embeddings stored in database (PostgreSQL recommended for pgvector).
"""

import json
import logging
import asyncio
from typing import List, Tuple
from io import BytesIO

import PyPDF2
from docx import Document as DocxDocument
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

# Fast embedding model — 384 dims, < 100MB
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
CHUNK_SIZE = 512  # tokens per chunk
CHUNK_OVERLAP = 50  # tokens


class DocumentProcessor:
    def __init__(self):
        self.model = SentenceTransformer(EMBEDDING_MODEL)

    def chunk_text(self, text: str) -> List[str]:
        """Split text into overlapping chunks."""
        # Simple token-count approximation: 1 token ≈ 4 chars
        words = text.split()
        chunks = []
        current_chunk = []
        current_tokens = 0

        for word in words:
            word_tokens = len(word) // 4 + 1
            if current_tokens + word_tokens > CHUNK_SIZE and current_chunk:
                # Save chunk
                chunks.append(" ".join(current_chunk))
                # Keep overlap
                current_chunk = current_chunk[-int(CHUNK_OVERLAP / 2) :]
                current_tokens = sum(len(w) // 4 + 1 for w in current_chunk)

            current_chunk.append(word)
            current_tokens += word_tokens

        if current_chunk:
            chunks.append(" ".join(current_chunk))

        return chunks

    def embed_text(self, text: str) -> List[float]:
        """Generate embedding for text chunk."""
        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding.tolist()

    def extract_pdf(self, file_bytes: bytes) -> str:
        """Extract text from PDF."""
        pdf = PyPDF2.PdfReader(BytesIO(file_bytes))
        text = ""
        for page in pdf.pages:
            text += page.extract_text() + "\n"
        return text.strip()

    def extract_docx(self, file_bytes: bytes) -> str:
        """Extract text from DOCX."""
        doc = DocxDocument(BytesIO(file_bytes))
        text = "\n".join(para.text for para in doc.paragraphs)
        return text.strip()

    def extract_txt(self, file_bytes: bytes) -> str:
        """Extract text from TXT."""
        return file_bytes.decode("utf-8", errors="ignore").strip()

    async def process_document(
        self, file_bytes: bytes, filename: str, file_type: str
    ) -> Tuple[List[str], List[List[float]]]:
        """
        Process document: extract → chunk → embed.
        Returns (chunks, embeddings).
        """
        # Extract
        if file_type == "pdf":
            text = self.extract_pdf(file_bytes)
        elif file_type == "docx":
            text = self.extract_docx(file_bytes)
        elif file_type == "txt":
            text = self.extract_txt(file_bytes)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")

        if not text or len(text.strip()) < 10:
            raise ValueError("Document has no extractable text")

        # Chunk
        chunks = self.chunk_text(text)
        logger.info(f"Document {filename}: {len(chunks)} chunks")

        # Embed (in batches to avoid memory issues)
        embeddings = []
        batch_size = 32
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            batch_embeddings = self.model.encode(batch, convert_to_numpy=True)
            embeddings.extend(batch_embeddings.tolist())
            logger.info(f"Embedded {min(i + batch_size, len(chunks))}/{len(chunks)}")

        return chunks, embeddings


processor = DocumentProcessor()
