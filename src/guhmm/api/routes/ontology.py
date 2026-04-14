"""Ontology Explorer routes — Sprint 32.

Browse institutions (767), parameters (235), relationships (1,840),
and legal bases (120). Supports pagination, filtering, and search.
All queries use parameterized SQL. In-memory fallback from data loader.
"""

import logging
import re
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from guhmm.api.deps import get_db_connection
from guhmm.api.models import (
    InstitutionDetail,
    InstitutionListResponse,
    InstitutionSummary,
    LegalBasisDetail,
    LegalBasisListResponse,
    LegalBasisSummary,
    OntologySummaryResponse,
    ParameterDetail,
    ParameterListResponse,
    ParameterSummary,
    RelationshipListResponse,
    RelationshipSummary,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/ontology", tags=["ontology"])

# Input validation patterns
_VALID_SEARCH = re.compile(r"^[A-Za-z0-9 \-&'.()]{1,100}$")
_VALID_FILTER = re.compile(r"^[A-Za-z_]{1,64}$")
_VALID_UUID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)

# ── Lazy in-memory cache ─────────────────────────────────────────

_cache: dict[str, Any] = {}


def _get_cache() -> dict[str, Any]:
    """Lazily load ontology data from Python data modules."""
    if not _cache:
        from guhmm.data.loader import (
            _collect_institutions,
            _collect_legal_bases,
            _collect_parameters,
            _collect_relationships,
        )

        raw_insts = _collect_institutions()
        raw_params = _collect_parameters()
        raw_rels = _collect_relationships()
        raw_legal = _collect_legal_bases()

        # Build institution lookup by acronym for relationship resolution
        inst_by_acronym: dict[str, dict] = {}
        institutions: list[dict] = []
        for i, raw in enumerate(raw_insts):
            inst = {
                "id": str(i),
                "name": raw["name"],
                "acronym": raw["acronym"],
                "institution_type": raw["institution_type"].value
                if hasattr(raw["institution_type"], "value")
                else str(raw["institution_type"]),
                "tier": raw["tier"],
                "jurisdiction": raw["jurisdiction"].value
                if hasattr(raw["jurisdiction"], "value")
                else str(raw["jurisdiction"]),
                "is_gsib": raw.get("is_gsib", False),
                "gsib_bucket": raw.get("gsib_bucket"),
                "lei": raw.get("lei"),
                "bic": raw.get("bic"),
                "notes": raw.get("notes"),
            }
            institutions.append(inst)
            inst_by_acronym[raw["acronym"]] = inst

        # Build legal basis lookup by name for parameter linking
        legal_by_name: dict[str, dict] = {}
        legal_bases: list[dict] = []
        for i, raw in enumerate(raw_legal):
            lb = {
                "id": str(i),
                "name": raw["name"],
                "citation": raw.get("citation"),
                "document_type": raw.get("document_type", ""),
                "jurisdiction": raw["jurisdiction"].value
                if hasattr(raw["jurisdiction"], "value")
                else str(raw["jurisdiction"]),
                "effective_date": raw.get("effective_date"),
                "url": raw.get("url"),
            }
            legal_bases.append(lb)
            legal_by_name[raw["name"]] = lb

        parameters: list[dict] = []
        for i, raw in enumerate(raw_params):
            lb_name = raw.get("legal_basis")
            lb = legal_by_name.get(lb_name) if lb_name else None
            parameters.append({
                "id": str(i),
                "name": raw["name"],
                "value": raw["value"],
                "unit": raw.get("unit"),
                "parameter_type": raw["parameter_type"].value
                if hasattr(raw["parameter_type"], "value")
                else str(raw["parameter_type"]),
                "jurisdiction": raw["jurisdiction"].value
                if hasattr(raw["jurisdiction"], "value")
                else str(raw["jurisdiction"]),
                "legal_basis_name": lb_name,
                "legal_basis_id": lb["id"] if lb else None,
                "legal_basis_citation": lb["citation"] if lb else None,
                "legal_basis_url": lb["url"] if lb else None,
                "notes": raw.get("notes"),
            })

        relationships: list[dict] = []
        for i, raw in enumerate(raw_rels):
            src = raw.get("source_acronym", raw.get("source", ""))
            tgt = raw.get("target_acronym", raw.get("target", ""))
            src_inst = inst_by_acronym.get(src, {})
            tgt_inst = inst_by_acronym.get(tgt, {})
            relationships.append({
                "id": str(i),
                "source_acronym": src,
                "source_name": src_inst.get("name", src),
                "target_acronym": tgt,
                "target_name": tgt_inst.get("name", tgt),
                "relationship_type": raw["relationship_type"].value
                if hasattr(raw["relationship_type"], "value")
                else str(raw["relationship_type"]),
                "value": raw.get("value"),
                "notes": raw.get("notes"),
            })

        _cache["institutions"] = institutions
        _cache["parameters"] = parameters
        _cache["relationships"] = relationships
        _cache["legal_bases"] = legal_bases
        _cache["inst_by_acronym"] = inst_by_acronym

    return _cache


def clear_cache() -> None:
    """Clear the in-memory cache (for testing)."""
    _cache.clear()


def set_cache(data: dict[str, Any]) -> None:
    """Set cache directly (for testing)."""
    _cache.clear()
    _cache.update(data)


# ── Validation helpers ───────────────────────────────────────────


def _validate_search(search: str | None) -> None:
    if search and not _VALID_SEARCH.match(search):
        raise HTTPException(status_code=400, detail="Invalid search query")


def _validate_filter(value: str | None, name: str) -> None:
    if value and not _VALID_FILTER.match(value):
        raise HTTPException(status_code=400, detail=f"Invalid {name} filter")


# ── Summary endpoint ─────────────────────────────────────────────


@router.get("/summary", response_model=OntologySummaryResponse)
async def ontology_summary() -> OntologySummaryResponse:
    """Aggregate ontology statistics."""
    conn = get_db_connection()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM institutions")
                total_inst = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM parameters")
                total_params = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM relationships")
                total_rels = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM legal_bases")
                total_lb = cur.fetchone()[0]
                cur.execute(
                    "SELECT COUNT(*) FROM institutions WHERE is_gsib = TRUE"
                )
                gsib_count = cur.fetchone()[0]
                cur.execute(
                    "SELECT tier::text, COUNT(*) FROM institutions GROUP BY tier ORDER BY tier"
                )
                by_tier = {str(r[0]): r[1] for r in cur.fetchall()}
                cur.execute(
                    "SELECT institution_type, COUNT(*) FROM institutions GROUP BY institution_type"
                )
                by_type = {r[0]: r[1] for r in cur.fetchall()}
                cur.execute(
                    "SELECT jurisdiction, COUNT(*) FROM institutions GROUP BY jurisdiction"
                )
                by_jur = {r[0]: r[1] for r in cur.fetchall()}
        finally:
            conn.close()

        return OntologySummaryResponse(
            total_institutions=total_inst,
            total_parameters=total_params,
            total_relationships=total_rels,
            total_legal_bases=total_lb,
            gsib_count=gsib_count,
            institutions_by_tier=by_tier,
            institutions_by_type=by_type,
            institutions_by_jurisdiction=by_jur,
        )

    # In-memory fallback
    cache = _get_cache()
    insts = cache["institutions"]
    by_tier: dict[str, int] = {}
    by_type: dict[str, int] = {}
    by_jur: dict[str, int] = {}
    gsib = 0
    for inst in insts:
        t = str(inst["tier"])
        by_tier[t] = by_tier.get(t, 0) + 1
        by_type[inst["institution_type"]] = by_type.get(inst["institution_type"], 0) + 1
        by_jur[inst["jurisdiction"]] = by_jur.get(inst["jurisdiction"], 0) + 1
        if inst["is_gsib"]:
            gsib += 1

    return OntologySummaryResponse(
        total_institutions=len(insts),
        total_parameters=len(cache["parameters"]),
        total_relationships=len(cache["relationships"]),
        total_legal_bases=len(cache["legal_bases"]),
        gsib_count=gsib,
        institutions_by_tier=by_tier,
        institutions_by_type=by_type,
        institutions_by_jurisdiction=by_jur,
    )


# ── Institution endpoints ────────────────────────────────────────


@router.get("/institutions", response_model=InstitutionListResponse)
async def list_institutions(
    tier: int | None = Query(None, ge=1, le=17, description="Filter by tier"),
    jurisdiction: str | None = Query(None, description="Filter by jurisdiction"),
    institution_type: str | None = Query(None, description="Filter by type"),
    is_gsib: bool | None = Query(None, description="Filter G-SIBs only"),
    search: str | None = Query(None, description="Search name/acronym"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> InstitutionListResponse:
    """List institutions with pagination and filtering."""
    _validate_search(search)
    _validate_filter(jurisdiction, "jurisdiction")
    _validate_filter(institution_type, "institution_type")

    conn = get_db_connection()
    if conn is not None:
        try:
            conditions: list[str] = []
            params: list[Any] = []
            if tier is not None:
                conditions.append("tier = %s")
                params.append(tier)
            if jurisdiction:
                conditions.append("jurisdiction = %s")
                params.append(jurisdiction)
            if institution_type:
                conditions.append("institution_type = %s")
                params.append(institution_type)
            if is_gsib is not None:
                conditions.append("is_gsib = %s")
                params.append(is_gsib)
            if search:
                conditions.append("(name ILIKE %s OR acronym ILIKE %s)")
                params.extend([f"%{search}%", f"%{search}%"])

            where = "WHERE " + " AND ".join(conditions) if conditions else ""

            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT COUNT(*) FROM institutions {where}",
                    tuple(params),
                )
                total = cur.fetchone()[0]
                cur.execute(
                    f"""SELECT id, name, acronym, institution_type, tier,
                              jurisdiction, is_gsib, gsib_bucket
                       FROM institutions {where}
                       ORDER BY tier, acronym
                       OFFSET %s LIMIT %s""",
                    tuple(params + [offset, limit]),
                )
                rows = cur.fetchall()
        finally:
            conn.close()

        return InstitutionListResponse(
            institutions=[
                InstitutionSummary(
                    id=str(r[0]), name=r[1], acronym=r[2],
                    institution_type=r[3], tier=r[4], jurisdiction=r[5],
                    is_gsib=r[6], gsib_bucket=r[7],
                )
                for r in rows
            ],
            total=total, offset=offset, limit=limit,
        )

    # In-memory fallback
    cache = _get_cache()
    items = cache["institutions"]
    if tier is not None:
        items = [i for i in items if i["tier"] == tier]
    if jurisdiction:
        items = [i for i in items if i["jurisdiction"] == jurisdiction]
    if institution_type:
        items = [i for i in items if i["institution_type"] == institution_type]
    if is_gsib is not None:
        items = [i for i in items if i["is_gsib"] == is_gsib]
    if search:
        q = search.lower()
        items = [
            i for i in items
            if q in i["name"].lower() or q in i["acronym"].lower()
        ]

    total = len(items)
    page = items[offset : offset + limit]
    return InstitutionListResponse(
        institutions=[InstitutionSummary(**{k: v for k, v in i.items()
                       if k in InstitutionSummary.model_fields}) for i in page],
        total=total, offset=offset, limit=limit,
    )


@router.get("/institutions/{inst_id}", response_model=InstitutionDetail)
async def get_institution(inst_id: str) -> InstitutionDetail:
    """Get institution detail."""
    conn = get_db_connection()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT id, name, acronym, institution_type, tier,
                              jurisdiction, is_gsib, gsib_bucket, lei, bic, notes
                       FROM institutions WHERE id = %s""",
                    (inst_id,),
                )
                row = cur.fetchone()
        finally:
            conn.close()

        if not row:
            raise HTTPException(status_code=404, detail="Institution not found")

        return InstitutionDetail(
            id=str(row[0]), name=row[1], acronym=row[2],
            institution_type=row[3], tier=row[4], jurisdiction=row[5],
            is_gsib=row[6], gsib_bucket=row[7], lei=row[8],
            bic=row[9], notes=row[10],
        )

    # In-memory fallback
    cache = _get_cache()
    for inst in cache["institutions"]:
        if inst["id"] == inst_id:
            return InstitutionDetail(**{k: v for k, v in inst.items()
                                        if k in InstitutionDetail.model_fields})
    raise HTTPException(status_code=404, detail="Institution not found")


# ── Parameter endpoints ──────────────────────────────────────────


@router.get("/parameters", response_model=ParameterListResponse)
async def list_parameters(
    parameter_type: str | None = Query(None, description="Filter by type"),
    jurisdiction: str | None = Query(None, description="Filter by jurisdiction"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> ParameterListResponse:
    """List parameters with pagination and filtering."""
    _validate_filter(parameter_type, "parameter_type")
    _validate_filter(jurisdiction, "jurisdiction")

    conn = get_db_connection()
    if conn is not None:
        try:
            conditions: list[str] = []
            params: list[Any] = []
            if parameter_type:
                conditions.append("p.parameter_type = %s")
                params.append(parameter_type)
            if jurisdiction:
                conditions.append("p.jurisdiction = %s")
                params.append(jurisdiction)

            where = "WHERE " + " AND ".join(conditions) if conditions else ""

            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT COUNT(*) FROM parameters p {where}",
                    tuple(params),
                )
                total = cur.fetchone()[0]
                cur.execute(
                    f"""SELECT p.id, p.name, p.value, p.unit, p.parameter_type,
                              p.jurisdiction, lb.name
                       FROM parameters p
                       LEFT JOIN legal_bases lb ON p.legal_basis_id = lb.id
                       {where}
                       ORDER BY p.name
                       OFFSET %s LIMIT %s""",
                    tuple(params + [offset, limit]),
                )
                rows = cur.fetchall()
        finally:
            conn.close()

        return ParameterListResponse(
            parameters=[
                ParameterSummary(
                    id=str(r[0]), name=r[1], value=r[2], unit=r[3],
                    parameter_type=r[4], jurisdiction=r[5],
                    legal_basis_name=r[6],
                )
                for r in rows
            ],
            total=total, offset=offset, limit=limit,
        )

    # In-memory fallback
    cache = _get_cache()
    items = cache["parameters"]
    if parameter_type:
        items = [p for p in items if p["parameter_type"] == parameter_type]
    if jurisdiction:
        items = [p for p in items if p["jurisdiction"] == jurisdiction]

    total = len(items)
    page = items[offset : offset + limit]
    return ParameterListResponse(
        parameters=[
            ParameterSummary(
                id=p["id"], name=p["name"], value=p["value"], unit=p.get("unit"),
                parameter_type=p["parameter_type"], jurisdiction=p["jurisdiction"],
                legal_basis_name=p.get("legal_basis_name"),
            )
            for p in page
        ],
        total=total, offset=offset, limit=limit,
    )


@router.get("/parameters/{param_id}", response_model=ParameterDetail)
async def get_parameter(param_id: str) -> ParameterDetail:
    """Get parameter detail with legal basis info."""
    conn = get_db_connection()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT p.id, p.name, p.value, p.unit, p.parameter_type,
                              p.jurisdiction, p.legal_basis_id, p.notes,
                              lb.name, lb.citation, lb.url
                       FROM parameters p
                       LEFT JOIN legal_bases lb ON p.legal_basis_id = lb.id
                       WHERE p.id = %s""",
                    (param_id,),
                )
                row = cur.fetchone()
        finally:
            conn.close()

        if not row:
            raise HTTPException(status_code=404, detail="Parameter not found")

        return ParameterDetail(
            id=str(row[0]), name=row[1], value=row[2], unit=row[3],
            parameter_type=row[4], jurisdiction=row[5],
            legal_basis_id=str(row[6]) if row[6] else None,
            notes=row[7], legal_basis_name=row[8],
            legal_basis_citation=row[9], legal_basis_url=row[10],
        )

    # In-memory fallback
    cache = _get_cache()
    for p in cache["parameters"]:
        if p["id"] == param_id:
            return ParameterDetail(
                id=p["id"], name=p["name"], value=p["value"], unit=p.get("unit"),
                parameter_type=p["parameter_type"], jurisdiction=p["jurisdiction"],
                legal_basis_id=p.get("legal_basis_id"),
                legal_basis_name=p.get("legal_basis_name"),
                legal_basis_citation=p.get("legal_basis_citation"),
                legal_basis_url=p.get("legal_basis_url"),
                notes=p.get("notes"),
            )
    raise HTTPException(status_code=404, detail="Parameter not found")


# ── Relationship endpoints ───────────────────────────────────────


@router.get("/relationships", response_model=RelationshipListResponse)
async def list_relationships(
    relationship_type: str | None = Query(None, description="Filter by type"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> RelationshipListResponse:
    """List relationships with resolved institution names."""
    _validate_filter(relationship_type, "relationship_type")

    conn = get_db_connection()
    if conn is not None:
        try:
            conditions: list[str] = []
            params: list[Any] = []
            if relationship_type:
                conditions.append("r.relationship_type = %s")
                params.append(relationship_type)

            where = "WHERE " + " AND ".join(conditions) if conditions else ""

            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT COUNT(*) FROM relationships r {where}",
                    tuple(params),
                )
                total = cur.fetchone()[0]
                cur.execute(
                    f"""SELECT r.id, src.acronym, src.name, tgt.acronym, tgt.name,
                              r.relationship_type, r.value, r.notes
                       FROM relationships r
                       JOIN institutions src ON r.source_id = src.id
                       JOIN institutions tgt ON r.target_id = tgt.id
                       {where}
                       ORDER BY r.relationship_type, src.acronym
                       OFFSET %s LIMIT %s""",
                    tuple(params + [offset, limit]),
                )
                rows = cur.fetchall()
        finally:
            conn.close()

        return RelationshipListResponse(
            relationships=[
                RelationshipSummary(
                    id=str(r[0]), source_acronym=r[1], source_name=r[2],
                    target_acronym=r[3], target_name=r[4],
                    relationship_type=r[5], value=r[6], notes=r[7],
                )
                for r in rows
            ],
            total=total, offset=offset, limit=limit,
        )

    # In-memory fallback
    cache = _get_cache()
    items = cache["relationships"]
    if relationship_type:
        items = [r for r in items if r["relationship_type"] == relationship_type]

    total = len(items)
    page = items[offset : offset + limit]
    return RelationshipListResponse(
        relationships=[RelationshipSummary(**{k: v for k, v in r.items()
                        if k in RelationshipSummary.model_fields}) for r in page],
        total=total, offset=offset, limit=limit,
    )


# ── Legal basis endpoints ────────────────────────────────────────


@router.get("/legal-bases", response_model=LegalBasisListResponse)
async def list_legal_bases(
    jurisdiction: str | None = Query(None, description="Filter by jurisdiction"),
    document_type: str | None = Query(None, description="Filter by document type"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> LegalBasisListResponse:
    """List legal bases with pagination and filtering."""
    _validate_filter(jurisdiction, "jurisdiction")
    _validate_filter(document_type, "document_type")

    conn = get_db_connection()
    if conn is not None:
        try:
            conditions: list[str] = []
            params: list[Any] = []
            if jurisdiction:
                conditions.append("jurisdiction = %s")
                params.append(jurisdiction)
            if document_type:
                conditions.append("document_type = %s")
                params.append(document_type)

            where = "WHERE " + " AND ".join(conditions) if conditions else ""

            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT COUNT(*) FROM legal_bases {where}",
                    tuple(params),
                )
                total = cur.fetchone()[0]
                cur.execute(
                    f"""SELECT id, name, citation, document_type, jurisdiction,
                              effective_date, url
                       FROM legal_bases {where}
                       ORDER BY name
                       OFFSET %s LIMIT %s""",
                    tuple(params + [offset, limit]),
                )
                rows = cur.fetchall()
        finally:
            conn.close()

        return LegalBasisListResponse(
            legal_bases=[
                LegalBasisSummary(
                    id=str(r[0]), name=r[1], citation=r[2],
                    document_type=r[3], jurisdiction=r[4],
                    effective_date=r[5], url=r[6],
                )
                for r in rows
            ],
            total=total, offset=offset, limit=limit,
        )

    # In-memory fallback
    cache = _get_cache()
    items = cache["legal_bases"]
    if jurisdiction:
        items = [lb for lb in items if lb["jurisdiction"] == jurisdiction]
    if document_type:
        items = [lb for lb in items if lb["document_type"] == document_type]

    total = len(items)
    page = items[offset : offset + limit]
    return LegalBasisListResponse(
        legal_bases=[LegalBasisSummary(**{k: v for k, v in lb.items()
                      if k in LegalBasisSummary.model_fields}) for lb in page],
        total=total, offset=offset, limit=limit,
    )


@router.get("/legal-bases/{lb_id}", response_model=LegalBasisDetail)
async def get_legal_basis(lb_id: str) -> LegalBasisDetail:
    """Get legal basis detail with linked parameters."""
    conn = get_db_connection()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT id, name, citation, document_type, jurisdiction,
                              effective_date, url
                       FROM legal_bases WHERE id = %s""",
                    (lb_id,),
                )
                row = cur.fetchone()
                if not row:
                    raise HTTPException(status_code=404, detail="Legal basis not found")

                cur.execute(
                    """SELECT id, name, value, unit, parameter_type, jurisdiction
                       FROM parameters WHERE legal_basis_id = %s
                       ORDER BY name""",
                    (lb_id,),
                )
                param_rows = cur.fetchall()
        finally:
            conn.close()

        return LegalBasisDetail(
            id=str(row[0]), name=row[1], citation=row[2],
            document_type=row[3], jurisdiction=row[4],
            effective_date=row[5], url=row[6],
            parameters=[
                ParameterSummary(
                    id=str(p[0]), name=p[1], value=p[2], unit=p[3],
                    parameter_type=p[4], jurisdiction=p[5],
                )
                for p in param_rows
            ],
        )

    # In-memory fallback
    cache = _get_cache()
    for lb in cache["legal_bases"]:
        if lb["id"] == lb_id:
            linked_params = [
                ParameterSummary(
                    id=p["id"], name=p["name"], value=p["value"],
                    unit=p.get("unit"), parameter_type=p["parameter_type"],
                    jurisdiction=p["jurisdiction"],
                )
                for p in cache["parameters"]
                if p.get("legal_basis_id") == lb_id
            ]
            return LegalBasisDetail(
                **{k: v for k, v in lb.items() if k in LegalBasisSummary.model_fields},
                parameters=linked_params,
            )
    raise HTTPException(status_code=404, detail="Legal basis not found")
