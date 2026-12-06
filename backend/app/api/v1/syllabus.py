import hashlib
import logging
import math
import uuid
from collections import Counter
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user
from app.db.session import get_db
from app.infrastructure.cache import redis_cache
from app.infrastructure.rate_limiter import enforce_rate_limit, expensive_limiter
from app.models import Concept, ConceptPrerequisite, Course, Resource as ResourceModel, SyllabusRecord, SyllabusVersion, User
from app.schemas.learning import Resource
from app.services.audit import record_event
from app.services.document_processing import process_resource_by_id, queue_document_processing
from app.services.storage import storage
from app.services.syllabus_service import SyllabusTopic, extract_course_profile, extract_prerequisite_candidates, extract_syllabus_facts, extract_syllabus_topics, select_syllabus_course_section
from ml.concept_mapping.concept_identity import SourceConceptIdentity, source_concept_identity, unique_name_keys
from ml.concept_mapping.text_cleaner import canonical_key, clean_text

router = APIRouter()
logger = logging.getLogger(__name__)


class SyllabusRequest(BaseModel):
    """Bound the text accepted by the lightweight syllabus analysis endpoint."""

    text: str = Field(min_length=3, max_length=200_000)


class RoadmapProfileReviewRequest(BaseModel):
    """Validate a human decision and optional corrections to extracted planning metadata."""

    status: str = Field(pattern="^(verified|rejected|pending_review)$")
    course_type: str | None = Field(default=None, pattern="^(generic|theory|numerical_theory|theory_lab|programming|project|cad|language|objective_hss|health_practice)$")
    lecture_hours: float | None = Field(default=None, ge=0, le=1000)
    tutorial_hours: float | None = Field(default=None, ge=0, le=1000)
    practical_hours: float | None = Field(default=None, ge=0, le=1000)
    experiential_hours: float | None = Field(default=None, ge=0, le=1000)
    unit_hours: dict[str, float] = Field(default_factory=dict)
    unit_assessment_scopes: dict[str, str] = Field(default_factory=dict)
    review_notes: str = Field(default="", max_length=2000)


def _owned_course(course_id: str, user: User, db: Session) -> Course:
    """Resolve a course owned by the authenticated learner."""
    course = db.scalar(select(Course).where(Course.id == course_id, Course.owner_id == user.id))
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


def _owned_syllabus(resource_id: str, user: User, db: Session) -> ResourceModel:
    """Resolve an uploaded syllabus copy inside a course owned by the caller."""
    resource = db.scalar(
        select(ResourceModel)
        .join(Course, Course.id == ResourceModel.course_id)
        .where(
            ResourceModel.id == resource_id,
            ResourceModel.kind == "syllabus_pdf",
            Course.owner_id == user.id,
        )
    )
    if resource is None:
        raise HTTPException(status_code=404, detail="Syllabus copy not found")
    return resource


def _profile_response(version: SyllabusVersion | None) -> dict:
    """Return a stable optional-profile response without exposing malformed stored JSON."""
    if version is None or not version.roadmap_profile:
        return {"available": False, "syllabus_version_id": version.id if version else None, "status": "not_available", "profile": {}, "review_notes": ""}
    return {
        "available": True,
        "syllabus_version_id": version.id,
        "status": version.roadmap_profile_status,
        "profile": version.roadmap_profile,
        "review_notes": version.roadmap_profile_review_notes,
    }


def _apply_profile_estimates(db: Session, version: SyllabusVersion, profile: dict[str, object]) -> None:
    """Allocate reviewed total workload across ordered units without double-counting subtopics."""
    concepts = list(db.scalars(select(Concept).where(Concept.syllabus_version_id == version.id)).all())
    if not concepts:
        return
    raw_modalities = profile.get("modality_hours", {})
    modalities = raw_modalities if isinstance(raw_modalities, dict) else {}
    total_hours = sum(float(value) for value in modalities.values() if isinstance(value, (int, float)) and value >= 0)
    raw_units = profile.get("units", [])
    units = [item for item in raw_units if isinstance(item, dict)] if isinstance(raw_units, list) else []
    unit_hours = {
        int(item["sequence"]): float(item["hours"])
        for item in units
        if isinstance(item.get("sequence"), int) and isinstance(item.get("hours"), (int, float)) and float(item["hours"]) > 0
    }
    groups: dict[int | None, list[Concept]] = {}
    for concept in concepts:
        groups.setdefault(concept.unit_sequence, []).append(concept)
    weighted_sequences = [sequence for sequence in groups if sequence is not None]
    weight_total = sum(unit_hours.get(sequence, 1.0) for sequence in weighted_sequences)
    if total_hours <= 0:
        total_hours = sum(unit_hours.values())
    for sequence, values in groups.items():
        if sequence is None or total_hours <= 0 or weight_total <= 0:
            for concept in values:
                if concept.estimated_minutes is None:
                    concept.estimated_minutes = 25 + concept.difficulty * 10
            continue
        unit_minutes = max(len(values) * 10, round(total_hours * 60 * unit_hours.get(sequence, 1.0) / weight_total))
        base, remainder = divmod(unit_minutes, len(values))
        for index, concept in enumerate(sorted(values, key=lambda item: (item.source_page or 0, item.name.casefold(), item.id))):
            concept.estimated_minutes = max(10, base + (1 if index < remainder else 0))


@router.post("/analyze")
def analyze_syllabus(payload: SyllabusRequest, _: User = Depends(get_current_user)) -> dict:
    """Extract syllabus topic candidates from submitted text without persisting it."""
    topics = extract_syllabus_topics(payload.text, limit=100)
    profile = extract_course_profile(payload.text)
    return {
        "topics": [topic.name for topic in topics],
        "topic_details": [
            {"name": topic.name, "unit_label": topic.unit_label, "source_page": topic.source_page}
            for topic in topics
        ],
        "count": len(topics),
        "course_profile": profile.to_dict() if profile.has_planning_metadata else None,
        "status": "completed",
    }


@router.get("/sources", response_model=list[Resource])
def list_syllabus_sources(
    course_id: str = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Resource]:
    """List stored syllabus PDF copies for one learner-owned course."""
    _owned_course(course_id, current_user, db)
    sources = db.scalars(
        select(ResourceModel)
        .where(ResourceModel.course_id == course_id, ResourceModel.kind == "syllabus_pdf")
        .order_by(ResourceModel.created_at.desc())
    ).all()
    return [Resource.model_validate(source) for source in sources]


@router.post("/sources/upload", response_model=Resource, status_code=201)
async def upload_syllabus_source(
    request: Request,
    course_id: str = Query(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Resource:
    """Store a size-bounded PDF syllabus copy as the course's source document."""
    enforce_rate_limit(request, expensive_limiter)
    _owned_course(course_id, current_user, db)
    if file.content_type != "application/pdf" or Path(file.filename or "").suffix.lower() != ".pdf":
        raise HTTPException(status_code=415, detail="Only PDF syllabus copies are supported")
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Syllabus PDF exceeds the configured upload limit")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="Uploaded content is not a valid PDF")
    source_key = f"syllabus-{uuid.uuid4()}.pdf"
    try:
        storage.put_bytes(source_key, data, content_type="application/pdf")
        resource = ResourceModel(
            course_id=course_id,
            title=Path(file.filename or "syllabus.pdf").name[:240],
            kind="syllabus_pdf",
            storage_key=source_key,
            checksum=hashlib.sha256(data).hexdigest(),
            processing_status="uploaded",
        )
        db.add(resource)
        db.commit()
        db.refresh(resource)
    except Exception:
        db.rollback()
        try:
            storage.delete(source_key)
        except Exception:
            logger.exception("Failed to remove uncommitted syllabus object: %s", source_key)
        raise
    redis_cache.delete(f"courses:{current_user.id}")
    return Resource.model_validate(resource)


@router.post("/sources/{resource_id}/process", response_model=Resource)
def process_syllabus_source(
    resource_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Resource:
    """Queue extraction of a stored syllabus PDF using the configured processing mode."""
    resource = _owned_syllabus(resource_id, current_user, db)
    if not resource.storage_key:
        raise HTTPException(status_code=422, detail="Syllabus PDF storage is unavailable")
    queued = queue_document_processing(resource, db)
    redis_cache.delete(f"courses:{current_user.id}")
    if queued and settings.document_processing_mode == "background":
        background_tasks.add_task(process_resource_by_id, resource.id)
    return Resource.model_validate(resource)


@router.post("/sources/{resource_id}/generate-map")
def generate_concept_map_from_syllabus(
    resource_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Create missing course concepts from extracted syllabus topics and record a version."""
    source = _owned_syllabus(resource_id, current_user, db)
    if source.processing_status != "processed" or not source.processed_key:
        raise HTTPException(status_code=409, detail="Process this syllabus copy before generating its concept map")
    if source.course_id is None:
        raise HTTPException(status_code=422, detail="Syllabus copy is not attached to a course")
    text = storage.read_bytes(source.processed_key).decode("utf-8", errors="replace")
    course = _owned_course(source.course_id, current_user, db)
    course_text = select_syllabus_course_section(text, course.code)
    if course_text == "":
        raise HTTPException(status_code=422, detail=f"This multi-course syllabus does not contain course code {course.code}")
    syllabus_text = course_text if course_text is not None else text
    topic_limit = 300
    topics = extract_syllabus_topics(syllabus_text, limit=topic_limit + 1)
    if len(topics) > topic_limit:
        raise HTTPException(status_code=422, detail=f"The syllabus section exceeds {topic_limit} topics. Upload the syllabus for this subject only.")
    if not topics:
        raise HTTPException(status_code=422, detail="No syllabus topics could be extracted from this PDF")
    extracted_profile = extract_course_profile(syllabus_text, course.code, course.title)
    profile = extracted_profile.to_dict() if extracted_profile.has_planning_metadata else {}

    version = db.scalar(select(SyllabusVersion).where(SyllabusVersion.source_resource_id == source.id))
    if version is None:
        version = SyllabusVersion(course_id=source.course_id, label=source.title[:120], source_resource_id=source.id)
        db.add(version)
        db.flush()
    version.roadmap_profile = profile
    version.roadmap_profile_status = "pending_review"
    version.roadmap_profile_review_notes = ""

    existing = list(db.scalars(select(Concept).where(Concept.course_id == source.course_id)).all())
    existing_by_id = {concept.id: concept for concept in existing}
    previous_parent_names = {
        concept.id: existing_by_id[concept.parent_concept_id].name
        if concept.parent_concept_id in existing_by_id
        else None
        for concept in existing
    }
    existing_by_identity: dict[SourceConceptIdentity, list[Concept]] = {}
    existing_by_name: dict[str, list[Concept]] = {}
    for concept in existing:
        identity = source_concept_identity(
            concept.name,
            concept.unit_label,
            previous_parent_names[concept.id],
        )
        existing_by_identity.setdefault(identity, []).append(concept)
        existing_by_name.setdefault(canonical_key(concept.name), []).append(concept)
    # This course has one current map: older mapped topics stay stored for references
    # such as prior plans, but only concepts in this source version remain current.
    for concept in existing:
        if concept.syllabus_version_id is not None:
            concept.syllabus_version_id = None
            concept.unit_label = None
            concept.unit_sequence = None
            concept.source_page = None
    unique_source_names = unique_name_keys(topic.name for topic in topics)
    source_identities = {source_concept_identity(topic.name, topic.unit_label, topic.parent_label) for topic in topics}
    wrapped_identities = Counter(
        source_concept_identity(topic.legacy_wrapped_name, topic.unit_label, topic.parent_label)
        for topic in topics if topic.legacy_wrapped_name
    )
    claimed_existing: set[str] = set()
    current_entries: list[tuple[SyllabusTopic, Concept]] = []
    topics_per_unit: dict[str, int] = {}
    for topic in topics:
        if topic.unit_label:
            topics_per_unit[topic.unit_label] = topics_per_unit.get(topic.unit_label, 0) + 1
    added: list[Concept] = []
    reused: list[Concept] = []
    for topic in topics:
        normalized = clean_text(topic.name)
        if not normalized:
            continue
        identity = source_concept_identity(topic.name, topic.unit_label, topic.parent_label)
        exact_candidates = [
            candidate
            for candidate in existing_by_identity.get(identity, [])
            if candidate.id not in claimed_existing
        ]
        name_candidates = [
            candidate
            for candidate in existing_by_name.get(canonical_key(topic.name), [])
            if candidate.id not in claimed_existing
        ]
        # Exact source hierarchy is safest. A globally unique name may also be
        # reused across syllabus versions to preserve learner progress when the
        # publisher moved it to another unit.
        matched_concept = exact_candidates[0] if len(exact_candidates) == 1 else None
        if not exact_candidates and topic.legacy_wrapped_name:
            legacy_identity = source_concept_identity(topic.legacy_wrapped_name, topic.unit_label, topic.parent_label)
            legacy_matches = existing_by_identity.get(legacy_identity, [])
            # A one-to-one repair of an extracted line break should retain
            # the concept ID relied on by existing plans and question reviews.
            if (
                legacy_identity not in source_identities and wrapped_identities[legacy_identity] == 1
                and len(legacy_matches) == 1 and legacy_matches[0].id not in claimed_existing
            ):
                matched_concept = legacy_matches[0]
                matched_concept.name = topic.name[:200]
        if matched_concept is None and canonical_key(topic.name) in unique_source_names and len(name_candidates) == 1:
            matched_concept = name_candidates[0]
        if matched_concept is not None:
            concept = matched_concept
            concept.unit_label = topic.unit_label
            concept.unit_sequence = topic.unit_sequence
            concept.source_page = topic.source_page
            concept.syllabus_version_id = version.id
            reused.append(concept)
            claimed_existing.add(concept.id)
        else:
            concept = Concept(course_id=source.course_id, name=topic.name[:200], difficulty=1, status="not_started", unit_label=topic.unit_label, unit_sequence=topic.unit_sequence, source_page=topic.source_page, syllabus_version_id=version.id)
            db.add(concept)
            added.append(concept)
        current_entries.append((topic, concept))
        count_in_unit = topics_per_unit.get(topic.unit_label or "", 0)
        concept.estimated_minutes = max(10, round(topic.unit_hours * 60 / count_in_unit)) if topic.unit_hours and count_in_unit else None
        db.flush()
        prior_record = db.scalar(select(SyllabusRecord).where(
            SyllabusRecord.syllabus_version_id == version.id,
            SyllabusRecord.record_type == topic.record_type,
            SyllabusRecord.normalized_text == normalized,
            SyllabusRecord.unit_label == topic.unit_label,
            SyllabusRecord.parent_label == topic.parent_label,
            SyllabusRecord.source_page == topic.source_page,
        ))
        confidence = 0.82 if topic.unit_label and topic.source_page else 0.58
        if prior_record is None:
            db.add(SyllabusRecord(
                syllabus_version_id=version.id, source_resource_id=source.id, course_id=source.course_id,
                record_type=topic.record_type, source_page=topic.source_page, source_text=topic.name,
                normalized_text=normalized[:500], unit_label=topic.unit_label,
                parent_label=topic.parent_label, hours=topic.unit_hours, confidence=confidence,
                review_status="pending_review", mapped_concept_id=concept.id,
            ))
    # Resolve parents only against this source version. This avoids attaching a
    # repeated label to an identically named heading from another unit.
    current_by_unit_and_name: dict[tuple[str, str], list[Concept]] = {}
    for topic, concept in current_entries:
        key = (canonical_key(topic.unit_label or ""), canonical_key(topic.name))
        current_by_unit_and_name.setdefault(key, []).append(concept)
    for topic, concept in current_entries:
        if not topic.parent_label:
            concept.parent_concept_id = None
            continue
        parent_key = (canonical_key(topic.unit_label or ""), canonical_key(topic.parent_label))
        parent_candidates = [item for item in current_by_unit_and_name.get(parent_key, []) if item.id != concept.id]
        concept.parent_concept_id = parent_candidates[0].id if len(parent_candidates) == 1 else None
    # Preserve labeled syllabus outcomes, labs, assessment rules, and metadata as
    # page-linked facts without creating misleading concept-map nodes from them.
    for fact in extract_syllabus_facts(syllabus_text):
        normalized = clean_text(fact.source_text)
        prior_fact = db.scalar(select(SyllabusRecord).where(
            SyllabusRecord.syllabus_version_id == version.id,
            SyllabusRecord.record_type == fact.record_type,
            SyllabusRecord.normalized_text == normalized,
        ))
        if prior_fact is None:
            db.add(SyllabusRecord(
                syllabus_version_id=version.id, source_resource_id=source.id, course_id=source.course_id,
                record_type=fact.record_type, source_page=fact.source_page, source_text=fact.source_text,
                normalized_text=normalized[:500], unit_label=fact.unit_label, hours=fact.hours,
                confidence=0.58, review_status="pending_review",
            ))
    suggested_edges = 0
    current_by_name: dict[str, list[Concept]] = {}
    for topic, concept in current_entries:
        current_by_name.setdefault(canonical_key(topic.name), []).append(concept)
    for candidate in extract_prerequisite_candidates(syllabus_text):
        child_options = current_by_name.get(canonical_key(candidate.concept_name), [])
        prerequisite_options = current_by_name.get(canonical_key(candidate.prerequisite_name), [])
        child = child_options[0] if len(child_options) == 1 else None
        prerequisite = prerequisite_options[0] if len(prerequisite_options) == 1 else None
        if child is None or prerequisite is None or child.id == prerequisite.id:
            continue
        existing_edge = db.get(ConceptPrerequisite, (child.id, prerequisite.id))
        if existing_edge is None:
            db.add(ConceptPrerequisite(concept_id=child.id, prerequisite_id=prerequisite.id, status="proposed", source_page=candidate.source_page, confidence=0.78, rationale=candidate.source_text))
            suggested_edges += 1
    if profile:
        _apply_profile_estimates(db, version, profile)
    db.commit()
    redis_cache.delete(f"concepts:{current_user.id}:all")
    redis_cache.delete(f"concepts:{current_user.id}:{source.course_id}")
    redis_cache.delete(f"concepts:{current_user.id}:all:all-sources")
    redis_cache.delete(f"concepts:{current_user.id}:{source.course_id}:all-sources")
    redis_cache.delete(f"concepts:{current_user.id}:all:syllabus")
    redis_cache.delete(f"concepts:{current_user.id}:{source.course_id}:syllabus")
    redis_cache.delete(f"courses:{current_user.id}")
    for concept in [*added, *reused]:
        db.refresh(concept)
    return {
        "source_resource_id": source.id,
        "course_code": course.code,
        "syllabus_version_id": version.id,
        "topics_found": len(topics),
        "concepts_added": len(added),
        "concepts_reused": len(reused),
        "prerequisite_suggestions": suggested_edges,
        "roadmap_profile": _profile_response(version),
        "concepts": [
            {"id": concept.id, "name": concept.name, "course_id": concept.course_id, "unit_label": concept.unit_label, "unit_sequence": concept.unit_sequence, "source_page": concept.source_page, "parent_concept_id": concept.parent_concept_id, "estimated_minutes": concept.estimated_minutes}
            for concept in [*added, *reused]
        ],
    }


@router.get("/profile")
def get_syllabus_roadmap_profile(
    course_id: str = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return the newest extracted roadmap profile after enforcing course ownership."""
    _owned_course(course_id, current_user, db)
    version = db.scalar(
        select(SyllabusVersion)
        .where(SyllabusVersion.course_id == course_id)
        .order_by(SyllabusVersion.created_at.desc())
        .limit(1)
    )
    return _profile_response(version)


@router.post("/profile/{syllabus_version_id}/review")
def review_syllabus_roadmap_profile(
    syllabus_version_id: str,
    payload: RoadmapProfileReviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Apply bounded reviewer corrections before profile metadata controls a persisted plan."""
    version = db.scalar(
        select(SyllabusVersion)
        .join(Course, Course.id == SyllabusVersion.course_id)
        .where(SyllabusVersion.id == syllabus_version_id, Course.owner_id == current_user.id)
    )
    if version is None:
        raise HTTPException(status_code=404, detail="Syllabus roadmap profile not found")
    profile = dict(version.roadmap_profile)
    if not profile:
        raise HTTPException(status_code=409, detail="Generate a syllabus concept map before reviewing its roadmap profile")
    if payload.course_type is not None:
        profile["course_type"] = payload.course_type
    raw_modalities = profile.get("modality_hours", {})
    modalities = dict(raw_modalities) if isinstance(raw_modalities, dict) else {}
    overrides = {
        "lecture": payload.lecture_hours,
        "tutorial": payload.tutorial_hours,
        "practical": payload.practical_hours,
        "experiential": payload.experiential_hours,
    }
    for key, value in overrides.items():
        if value is not None:
            modalities[key] = value
    profile["modality_hours"] = modalities
    if payload.unit_assessment_scopes or payload.unit_hours:
        invalid = {value for value in payload.unit_assessment_scopes.values() if value not in {"both", "cie_only", "see_only"}}
        if invalid:
            raise HTTPException(status_code=422, detail="Unit assessment scopes must be both, cie_only, or see_only")
        if any(not math.isfinite(value) or value < 0 or value > 1000 for value in payload.unit_hours.values()):
            raise HTTPException(status_code=422, detail="Unit hours must be between 0 and 1000")
        raw_units = profile.get("units", [])
        units = [dict(item) for item in raw_units if isinstance(item, dict)] if isinstance(raw_units, list) else []
        known_labels = {str(item.get("label", "")) for item in units}
        unknown = (set(payload.unit_assessment_scopes) | set(payload.unit_hours)) - known_labels
        if unknown:
            raise HTTPException(status_code=422, detail=f"Unknown unit labels: {', '.join(sorted(unknown))}")
        for unit in units:
            label = str(unit.get("label", ""))
            if label in payload.unit_assessment_scopes:
                unit["assessment_scope"] = payload.unit_assessment_scopes[label]
            if label in payload.unit_hours:
                unit["hours"] = payload.unit_hours[label]
        profile["units"] = units
    version.roadmap_profile = profile
    version.roadmap_profile_status = payload.status
    version.roadmap_profile_review_notes = payload.review_notes.strip()
    if payload.status == "verified":
        _apply_profile_estimates(db, version, profile)
    record_event(
        db,
        "syllabus_roadmap_profile_reviewed",
        current_user.id,
        metadata={
            "course_id": version.course_id,
            "syllabus_version_id": version.id,
            "status": payload.status,
            "course_type": profile.get("course_type"),
            "modality_overrides": sorted(key for key, value in overrides.items() if value is not None),
            "unit_hour_overrides": sorted(payload.unit_hours),
            "unit_scope_overrides": sorted(payload.unit_assessment_scopes),
        },
    )
    db.commit()
    redis_cache.delete(f"concepts:{current_user.id}:all:all-sources")
    redis_cache.delete(f"concepts:{current_user.id}:{version.course_id}:all-sources")
    redis_cache.delete(f"concepts:{current_user.id}:all:syllabus")
    redis_cache.delete(f"concepts:{current_user.id}:{version.course_id}:syllabus")
    return _profile_response(version)


@router.get("/records")
def list_syllabus_records(
    course_id: str = Query(...),
    syllabus_version_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    """List parsed syllabus content and its version, page, confidence, and review state."""
    _owned_course(course_id, current_user, db)
    query = select(SyllabusRecord).where(SyllabusRecord.course_id == course_id)
    if syllabus_version_id:
        query = query.where(SyllabusRecord.syllabus_version_id == syllabus_version_id)
    return [
        {"id": row.id, "syllabus_version_id": row.syllabus_version_id, "source_resource_id": row.source_resource_id,
         "record_type": row.record_type, "source_page": row.source_page, "source_text": row.source_text,
         "normalized_text": row.normalized_text, "unit_label": row.unit_label, "parent_label": row.parent_label,
         "hours": row.hours, "confidence": row.confidence,
         "review_status": row.review_status, "mapped_concept_id": row.mapped_concept_id}
        for row in db.scalars(query.order_by(SyllabusRecord.source_page, SyllabusRecord.id)).all()
    ]


@router.post("/records/{record_id}/review")
def review_syllabus_record(
    record_id: str,
    status: str = Query(..., pattern="^(verified|rejected|pending_review)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Allow the owning learner to verify or reject an extracted topic record."""
    record = db.scalar(select(SyllabusRecord).join(Course, Course.id == SyllabusRecord.course_id).where(
        SyllabusRecord.id == record_id, Course.owner_id == current_user.id,
    ))
    if record is None:
        raise HTTPException(status_code=404, detail="Syllabus record not found")
    record.review_status = status
    db.commit()
    redis_cache.delete(f"concepts:{current_user.id}:all:all-sources")
    redis_cache.delete(f"concepts:{current_user.id}:{record.course_id}:all-sources")
    redis_cache.delete(f"concepts:{current_user.id}:all:syllabus")
    redis_cache.delete(f"concepts:{current_user.id}:{record.course_id}:syllabus")
    return {"id": record.id, "review_status": record.review_status}
