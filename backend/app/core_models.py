"""Core domain models for Release 1.

These models deliberately own orchestration state and references, not the
canonical data of Scout, Constructive, or other products.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, new_id


class CoreProduct(Base):
    __tablename__ = "core_products"
    __table_args__ = (
        UniqueConstraint("workspace_id", "product_key", name="uq_core_products_workspace_key"),
        CheckConstraint("status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')", name="ck_core_products_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    product_key: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CoreProject(Base):
    __tablename__ = "core_projects"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT', 'ACTIVE', 'COMPLETED', 'ARCHIVED')", name="ck_core_projects_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("core_products.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    objective: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CoreMission(Base):
    __tablename__ = "core_missions"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT', 'PLANNED', 'IN_PROGRESS', 'COMPLETED', 'BLOCKED', 'REJECTED')", name="ck_core_missions_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("core_projects.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    goal: Mapped[str] = mapped_column(Text)
    boundaries: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    risks: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    acceptance_criteria: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CoreSprint(Base):
    __tablename__ = "core_sprints"
    __table_args__ = (
        CheckConstraint("status IN ('PLANNED', 'ACTIVE', 'COMPLETED', 'BLOCKED')", name="ck_core_sprints_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("core_projects.id"), index=True)
    mission_id: Mapped[str] = mapped_column(ForeignKey("core_missions.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    goal: Mapped[str] = mapped_column(Text)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="PLANNED")
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CoreAgent(Base):
    __tablename__ = "core_agents"
    __table_args__ = (
        UniqueConstraint("workspace_id", "agent_key", name="uq_core_agents_workspace_key"),
        CheckConstraint("status IN ('AVAILABLE', 'BUSY', 'PAUSED', 'DISABLED')", name="ck_core_agents_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    agent_key: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(String(160))
    role: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    competencies: Mapped[list[str]] = mapped_column(JSON, default=list)
    allowed_tools: Mapped[list[str]] = mapped_column(JSON, default=list)
    allowed_actions: Mapped[list[str]] = mapped_column(JSON, default=list)
    limits: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    concurrency_limit: Mapped[int] = mapped_column(Integer, default=1)
    available: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(20), default="AVAILABLE")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CoreTask(Base):
    __tablename__ = "core_tasks"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT', 'PLANNED', 'IN_PROGRESS', 'IN_REVIEW', 'ACCEPTED', 'RETURNED', 'BLOCKED', 'CANCELLED')", name="ck_core_tasks_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("core_projects.id"), index=True)
    sprint_id: Mapped[str] = mapped_column(ForeignKey("core_sprints.id"), index=True)
    title: Mapped[str] = mapped_column(String(240))
    description: Mapped[str] = mapped_column(Text)
    acceptance_criteria: Mapped[list[str]] = mapped_column(JSON, default=list)
    required_competencies: Mapped[list[str]] = mapped_column(JSON, default=list)
    priority: Mapped[int] = mapped_column(Integer, default=3)
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    agent_id: Mapped[str | None] = mapped_column(ForeignKey("core_agents.id"), nullable=True, index=True)
    parent_task_id: Mapped[str | None] = mapped_column(ForeignKey("core_tasks.id"), nullable=True, index=True)
    remediation_verification_id: Mapped[str | None] = mapped_column(ForeignKey("core_verifications.id"), nullable=True, index=True)
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    return_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CoreTaskDependency(Base):
    __tablename__ = "core_task_dependencies"
    __table_args__ = (
        UniqueConstraint("dependent_task_id", "predecessor_task_id", name="uq_core_task_dependency_edge"),
        CheckConstraint("dependent_task_id <> predecessor_task_id", name="ck_core_task_dependency_not_self"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("core_projects.id"), index=True)
    dependent_task_id: Mapped[str] = mapped_column(ForeignKey("core_tasks.id"), index=True)
    predecessor_task_id: Mapped[str] = mapped_column(ForeignKey("core_tasks.id"), index=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CoreTaskAssignment(Base):
    __tablename__ = "core_task_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("core_projects.id"), index=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("core_tasks.id"), index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("core_agents.id"), index=True)
    assigned_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    assigned_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    released_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    release_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class CoreRun(Base):
    __tablename__ = "core_runs"
    __table_args__ = (
        CheckConstraint("status IN ('QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED', 'CANCELLED')", name="ck_core_runs_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("core_projects.id"), index=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("core_tasks.id"), index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("core_agents.id"), index=True)
    initiated_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(20), default="QUEUED", index=True)
    context: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    queued_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class CoreArtifact(Base):
    __tablename__ = "core_artifacts"
    __table_args__ = (
        UniqueConstraint("workspace_id", "artifact_key", "version", name="uq_core_artifact_version"),
        CheckConstraint("artifact_type IN ('DOCUMENT', 'LINK', 'FILE', 'IMAGE', 'BUILD', 'RELEASE', 'TEST_REPORT', 'SCREENSHOT', 'LOG')", name="ck_core_artifacts_type"),
        CheckConstraint("status IN ('DRAFT', 'SUBMITTED', 'APPROVED', 'REJECTED', 'SUPERSEDED')", name="ck_core_artifacts_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("core_tasks.id"), index=True)
    run_id: Mapped[str | None] = mapped_column(ForeignKey("core_runs.id"), nullable=True, index=True)
    artifact_key: Mapped[str] = mapped_column(String(120), default=new_id, index=True)
    artifact_type: Mapped[str] = mapped_column(String(60))
    name: Mapped[str] = mapped_column(String(240))
    uri: Mapped[str] = mapped_column(String(1000))
    version: Mapped[str] = mapped_column(String(80), default="1")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CoreVerification(Base):
    __tablename__ = "core_verifications"
    __table_args__ = (
        UniqueConstraint("workspace_id", "idempotency_key", name="uq_core_verification_idempotency"),
        CheckConstraint("status IN ('PENDING', 'PASS', 'FAIL', 'BLOCKED')", name="ck_core_verifications_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("core_tasks.id"), index=True)
    artifact_id: Mapped[str | None] = mapped_column(ForeignKey("core_artifacts.id"), nullable=True, index=True)
    qa_agent_id: Mapped[str | None] = mapped_column(ForeignKey("core_agents.id"), nullable=True, index=True)
    verifier_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(12), default="PENDING")
    result: Mapped[str] = mapped_column(String(12), default="PENDING")
    checklist: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    checked_artifact_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    defect: Mapped[str | None] = mapped_column(Text, nullable=True)
    remediation_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    remediation_task_id: Mapped[str | None] = mapped_column(ForeignKey("core_tasks.id"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class CoreProductionEvidence(Base):
    __tablename__ = "core_production_evidence"
    __table_args__ = (
        CheckConstraint("result IN ('PASS', 'FAIL')", name="ck_core_production_evidence_result"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("core_tasks.id"), index=True)
    run_id: Mapped[str | None] = mapped_column(ForeignKey("core_runs.id"), nullable=True, index=True)
    artifact_id: Mapped[str] = mapped_column(ForeignKey("core_artifacts.id"), index=True)
    public_url: Mapped[str] = mapped_column(String(1000))
    build_id: Mapped[str] = mapped_column(String(240))
    checked_at: Mapped[datetime] = mapped_column(DateTime)
    executor_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    screenshot_uri: Mapped[str] = mapped_column(String(1000))
    logs_uri: Mapped[str] = mapped_column(String(1000))
    checklist: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    result: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CoreEvent(Base):
    __tablename__ = "core_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(120))
    entity_type: Mapped[str] = mapped_column(String(80))
    entity_id: Mapped[str] = mapped_column(String(36), index=True)
    before_state: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    after_state: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    evidence: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    event_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class CoreMemory(Base):
    """Approved operating context, scoped below the workspace boundary."""

    __tablename__ = "core_memory"
    __table_args__ = (
        UniqueConstraint("workspace_id", "memory_key", "version", name="uq_core_memory_version"),
        CheckConstraint("scope_type IN ('BUSINESS', 'PRODUCT', 'PROJECT', 'TASK')", name="ck_core_memory_scope"),
        CheckConstraint("memory_type IN ('OWNER_PROFILE', 'BUSINESS_CONTEXT', 'PROJECT_CONTEXT', 'SESSION_SUMMARY', 'REFERENCE')", name="ck_core_memory_type"),
        CheckConstraint("status IN ('ACTIVE', 'ARCHIVED')", name="ck_core_memory_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    memory_key: Mapped[str] = mapped_column(String(120), index=True)
    scope_type: Mapped[str] = mapped_column(String(20))
    scope_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    memory_type: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(240))
    content: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    source_type: Mapped[str] = mapped_column(String(40), default="CREATOR")
    source_ref: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    supersedes_id: Mapped[str | None] = mapped_column(ForeignKey("core_memory.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CoreDecision(Base):
    """Decision registry entry; links context without copying product data."""

    __tablename__ = "core_decisions"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT', 'APPROVED', 'REJECTED', 'SUPERSEDED')", name="ck_core_decisions_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("core_products.id"), nullable=True, index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("core_projects.id"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(240))
    question: Mapped[str] = mapped_column(Text)
    decision: Mapped[str] = mapped_column(Text)
    rationale: Mapped[str] = mapped_column(Text)
    alternatives: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    version: Mapped[int] = mapped_column(Integer, default=1)
    supersedes_id: Mapped[str | None] = mapped_column(ForeignKey("core_decisions.id"), nullable=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    decided_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CoreSkill(Base):
    """Reusable skill contract; only VERIFIED records are executable."""

    __tablename__ = "core_skills"
    __table_args__ = (
        UniqueConstraint("workspace_id", "skill_key", "version", name="uq_core_skills_version"),
        CheckConstraint("status IN ('DRAFT', 'VERIFIED', 'DEPRECATED')", name="ck_core_skills_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    skill_key: Mapped[str] = mapped_column(String(120), index=True)
    name: Mapped[str] = mapped_column(String(240))
    purpose: Mapped[str] = mapped_column(Text)
    inputs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    procedure: Mapped[list[str]] = mapped_column(JSON, default=list)
    prohibitions: Mapped[list[str]] = mapped_column(JSON, default=list)
    outputs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    verification_criteria: Mapped[list[str]] = mapped_column(JSON, default=list)
    source_ref: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    supersedes_id: Mapped[str | None] = mapped_column(ForeignKey("core_skills.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    verified_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CoreClient(Base):
    """Workspace-scoped customer record owned by Core."""

    __tablename__ = "core_clients"
    __table_args__ = (
        UniqueConstraint("workspace_id", "client_key", name="uq_core_clients_workspace_key"),
        CheckConstraint("status IN ('ACTIVE', 'SUSPENDED', 'CLOSED')", name="ck_core_clients_status"),
        CheckConstraint("payment_status IN ('UNKNOWN', 'PAID', 'PAST_DUE', 'UNPAID')", name="ck_core_clients_payment_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    organization_id: Mapped[str | None] = mapped_column(ForeignKey("constructive_organizations.id", ondelete="SET NULL"), nullable=True, index=True)
    client_key: Mapped[str] = mapped_column(String(120))
    display_name: Mapped[str] = mapped_column(String(240))
    tariff_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    tariff_amount_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tariff_currency: Mapped[str] = mapped_column(String(3), default="RUB")
    card_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    card_limit_set_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", index=True)
    payment_status: Mapped[str] = mapped_column(String(20), default="UNKNOWN", index=True)
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    suspension_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    payment_recorded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    payment_recorded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    payment_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CoreClientInstruction(Base):
    """Append-only, versioned operating instruction for one Core client."""

    __tablename__ = "core_client_instructions"
    __table_args__ = (
        UniqueConstraint("client_id", "version", name="uq_core_client_instruction_version"),
        CheckConstraint("status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')", name="ck_core_client_instructions_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    client_id: Mapped[str] = mapped_column(ForeignKey("core_clients.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(240))
    content: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    source_ref: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    supersedes_id: Mapped[str | None] = mapped_column(ForeignKey("core_client_instructions.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT", index=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    approved_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CoreSchedule(Base):
    """Creator-approved mission schedule; execution is intentionally dry-run only."""

    __tablename__ = "core_schedules"
    __table_args__ = (
        UniqueConstraint("workspace_id", "schedule_key", name="uq_core_schedules_workspace_key"),
        CheckConstraint("status IN ('DRAFT', 'APPROVED', 'PAUSED', 'STOPPED')", name="ck_core_schedules_status"),
        CheckConstraint("mode = 'DRY_RUN'", name="ck_core_schedules_mode"),
        CheckConstraint("max_attempts BETWEEN 1 AND 5", name="ck_core_schedules_attempts"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    schedule_key: Mapped[str] = mapped_column(String(120))
    mission_id: Mapped[str] = mapped_column(ForeignKey("core_missions.id"), index=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("core_tasks.id"), index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("core_agents.id"), index=True)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Krasnoyarsk")
    cadence_type: Mapped[str] = mapped_column(String(80))
    cadence_config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    mode: Mapped[str] = mapped_column(String(20), default="DRY_RUN")
    status: Mapped[str] = mapped_column(String(20), default="DRAFT", index=True)
    max_attempts: Mapped[int] = mapped_column(Integer, default=1)
    approved_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CoreScheduleExecution(Base):
    """One idempotent dry-run attempt and its reviewable draft."""

    __tablename__ = "core_schedule_executions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "schedule_id", "idempotency_key", name="uq_core_schedule_execution_key"),
        CheckConstraint("status IN ('RUNNING', 'DRAFTED', 'FAILED', 'SKIPPED', 'STOPPED')", name="ck_core_schedule_executions_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    schedule_id: Mapped[str] = mapped_column(ForeignKey("core_schedules.id"), index=True)
    mission_id: Mapped[str] = mapped_column(ForeignKey("core_missions.id"), index=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("core_tasks.id"), index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("core_agents.id"), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(160))
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="RUNNING", index=True)
    draft: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
