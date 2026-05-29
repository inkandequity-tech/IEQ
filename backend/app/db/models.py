"""
Database models.
Schema is PostgreSQL-compatible (no SQLite-specific types used).
Switch DATABASE_URL to postgresql+asyncpg:// to migrate.
"""

from datetime import datetime, timezone
from typing import Optional
from enum import Enum

from sqlalchemy import String, Text, DateTime, Integer, Float, Boolean, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class JobType(str, Enum):
    """Job types — new capabilities added here."""
    CHAT = "chat"
    IMAGE_GENERATION = "image_generation"
    PDF_PROCESSING = "pdf_processing"
    DOCUMENT_SUMMARIZE = "document_summarize"
    RESEARCH = "research"
    BATCH_PROCESS = "batch_process"


class JobStatus(str, Enum):
    """Job lifecycle — server-controlled only."""
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Conversation(Base):
    __tablename__ = "conversations"

    id:            Mapped[int]           = mapped_column(Integer, primary_key=True)
    title:         Mapped[str]           = mapped_column(String(255), default="New Chat")
    connector_id:  Mapped[str]           = mapped_column(String(64))   # "lmstudio"
    model_key:     Mapped[str]           = mapped_column(String(255))  # snapshot at creation time
    created_at:    Mapped[datetime]      = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at:    Mapped[datetime]      = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    messages:      Mapped[list["Message"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id:              Mapped[int]           = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int]           = mapped_column(ForeignKey("conversations.id"))
    role:            Mapped[str]           = mapped_column(String(16))   # user / assistant / system
    content:         Mapped[str]           = mapped_column(Text)
    model_snapshot:  Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON: {connector, model, temp, context_length, etc}
    created_at:      Mapped[datetime]      = mapped_column(DateTime(timezone=True), default=utcnow)

    conversation:    Mapped["Conversation"] = relationship(back_populates="messages")


class Generation(Base):
    __tablename__ = "generations"

    id:            Mapped[int]            = mapped_column(Integer, primary_key=True)
    connector_id:  Mapped[str]            = mapped_column(String(64))   # "swarmui"
    model_key:     Mapped[str]            = mapped_column(String(255))
    prompt:        Mapped[str]            = mapped_column(Text)
    negative:      Mapped[Optional[str]]  = mapped_column(Text, nullable=True)
    width:         Mapped[int]            = mapped_column(Integer, default=1024)
    height:        Mapped[int]            = mapped_column(Integer, default=1024)
    steps:         Mapped[int]            = mapped_column(Integer, default=20)
    seed:          Mapped[int]            = mapped_column(Integer, default=-1)
    status:        Mapped[str]            = mapped_column(String(32), default="queued")  # queued / running / completed / cancelled / failed
    image_path:    Mapped[Optional[str]]  = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]]  = mapped_column(Text, nullable=True)
    created_at:    Mapped[datetime]       = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at:    Mapped[datetime]       = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ActivityEvent(Base):
    """Unified activity timeline — one row per user action across all services."""
    __tablename__ = "activity_events"

    id:            Mapped[int]           = mapped_column(Integer, primary_key=True)
    event_type:    Mapped[str]           = mapped_column(String(64))   # chat_message / image_generated / file_uploaded
    connector_id:  Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    title:         Mapped[str]           = mapped_column(String(255))
    detail:        Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ref_id:        Mapped[Optional[int]] = mapped_column(Integer, nullable=True)   # FK to conversation or generation
    ref_type:      Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_at:    Mapped[datetime]      = mapped_column(DateTime(timezone=True), default=utcnow)


class Job(Base):
    """Background job — decouples UI from long-running tasks."""
    __tablename__ = "jobs"

    id:             Mapped[int]           = mapped_column(Integer, primary_key=True)
    job_type:       Mapped[str]           = mapped_column(SQLEnum(JobType), nullable=False)
    status:         Mapped[str]           = mapped_column(SQLEnum(JobStatus), default=JobStatus.QUEUED)
    input_params:   Mapped[str]           = mapped_column(Text)  # JSON serialized input
    created_at:     Mapped[datetime]      = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at:     Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at:   Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    runs:           Mapped[list["JobRun"]]     = relationship(back_populates="job", cascade="all, delete-orphan")
    result:         Mapped[Optional["JobResult"]] = relationship(back_populates="job", uselist=False, cascade="all, delete-orphan")


class JobRun(Base):
    """Individual job execution attempt (for retries)."""
    __tablename__ = "job_runs"

    id:             Mapped[int]           = mapped_column(Integer, primary_key=True)
    job_id:         Mapped[int]           = mapped_column(ForeignKey("jobs.id"))
    attempt:        Mapped[int]           = mapped_column(Integer, default=1)
    status:         Mapped[str]           = mapped_column(SQLEnum(JobStatus), default=JobStatus.QUEUED)
    started_at:     Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at:   Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message:  Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    logs:           Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    job:            Mapped["Job"] = relationship(back_populates="runs")


class JobResult(Base):
    """Final result of a completed job."""
    __tablename__ = "job_results"

    id:             Mapped[int]           = mapped_column(Integer, primary_key=True)
    job_id:         Mapped[int]           = mapped_column(ForeignKey("jobs.id"), unique=True)
    output_data:    Mapped[str]           = mapped_column(Text)  # JSON serialized output
    created_at:     Mapped[datetime]      = mapped_column(DateTime(timezone=True), default=utcnow)

    job:            Mapped["Job"] = relationship(back_populates="result")


class Document(Base):
    """Uploaded document for RAG."""
    __tablename__ = "documents"

    id:             Mapped[int]           = mapped_column(Integer, primary_key=True)
    filename:       Mapped[str]           = mapped_column(String(255))
    file_type:      Mapped[str]           = mapped_column(String(16))  # "pdf", "docx", "txt"
    file_path:      Mapped[str]           = mapped_column(Text)  # S3 or local path
    file_size:      Mapped[int]           = mapped_column(Integer)
    status:         Mapped[str]           = mapped_column(String(32), default="uploaded")  # uploaded / processing / chunked / ready / failed
    metadata_json:  Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at:     Mapped[datetime]      = mapped_column(DateTime(timezone=True), default=utcnow)
    processed_at:   Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    chunks:         Mapped[list["DocumentChunk"]] = relationship(back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base):
    """Text chunk from a document."""
    __tablename__ = "document_chunks"

    id:             Mapped[int]           = mapped_column(Integer, primary_key=True)
    document_id:    Mapped[int]           = mapped_column(ForeignKey("documents.id"))
    chunk_index:    Mapped[int]           = mapped_column(Integer)  # order within document
    text:           Mapped[str]           = mapped_column(Text)  # raw chunk text
    embedding:      Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array of floats
    tokens:         Mapped[int]           = mapped_column(Integer, default=0)  # token count
    created_at:     Mapped[datetime]      = mapped_column(DateTime(timezone=True), default=utcnow)

    document:       Mapped["Document"] = relationship(back_populates="chunks")


class Agent(Base):
    """Multi-step autonomous agent."""
    __tablename__ = "agents"

    id:             Mapped[int]           = mapped_column(Integer, primary_key=True)
    name:           Mapped[str]           = mapped_column(String(255))
    agent_type:     Mapped[str]           = mapped_column(String(64))  # "research", "document_analyst", "code_generator"
    system_prompt:  Mapped[str]           = mapped_column(Text)  # Agent personality + instructions
    model_key:      Mapped[str]           = mapped_column(String(255))
    created_at:     Mapped[datetime]      = mapped_column(DateTime(timezone=True), default=utcnow)

    runs:           Mapped[list["AgentRun"]] = relationship(back_populates="agent", cascade="all, delete-orphan")


class AgentRun(Base):
    """Single execution of an agent (multi-step task)."""
    __tablename__ = "agent_runs"

    id:             Mapped[int]           = mapped_column(Integer, primary_key=True)
    agent_id:       Mapped[int]           = mapped_column(ForeignKey("agents.id"))
    user_goal:      Mapped[str]           = mapped_column(Text)  # What user asked for
    status:         Mapped[str]           = mapped_column(String(32), default="running")  # running / completed / failed
    steps:          Mapped[int]           = mapped_column(Integer, default=0)  # Number of steps executed
    max_steps:      Mapped[int]           = mapped_column(Integer, default=10)  # Safeguard against infinite loops
    final_result:   Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON result
    execution_log:  Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Step-by-step log
    created_at:     Mapped[datetime]      = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at:   Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    agent:          Mapped["Agent"] = relationship(back_populates="runs")


class ModelCapability(Base):
    """Model-to-capability mapping for smart routing."""
    __tablename__ = "model_capabilities"

    id:             Mapped[int]           = mapped_column(Integer, primary_key=True)
    model_key:      Mapped[str]           = mapped_column(String(255), unique=True)
    connector_id:   Mapped[str]           = mapped_column(String(64))
    capabilities:   Mapped[str]           = mapped_column(Text)  # JSON list: ["reasoning", "vision", "fast"]
    speed_rank:     Mapped[int]           = mapped_column(Integer, default=5)  # 1=fastest, 10=slowest
    cost_rank:      Mapped[int]           = mapped_column(Integer, default=5)  # 1=cheapest, 10=most expensive
    created_at:     Mapped[datetime]      = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at:     Mapped[datetime]      = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
