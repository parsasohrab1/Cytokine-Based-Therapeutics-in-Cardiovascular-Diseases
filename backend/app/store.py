"""Protocol persistence. SQLite locally, PostgreSQL when DATABASE_URL is set."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Integer, String, Text, create_engine, delete, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from app.engine import DATA, fit_score, load_index, score_protocol

_ENGINE = None
_SESSION = None


class Base(DeclarativeBase):
    pass


class ProtocolRow(Base):
    __tablename__ = "protocols"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))
    orcid: Mapped[str] = mapped_column(String(24), default="")
    origin: Mapped[str] = mapped_column(String(24), default="investigator")
    version: Mapped[int] = mapped_column(Integer, default=1)
    payload: Mapped[str] = mapped_column(Text)
    deleted: Mapped[bool] = mapped_column(Boolean, default=False)


class VersionRow(Base):
    __tablename__ = "protocol_versions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    protocol_id: Mapped[str] = mapped_column(String(40), index=True)
    version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[str] = mapped_column(String(40))
    payload: Mapped[str] = mapped_column(Text)


class ScoreRow(Base):
    __tablename__ = "score_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    protocol_id: Mapped[str] = mapped_column(String(40), index=True)
    version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[str] = mapped_column(String(40))
    feasibility: Mapped[int] = mapped_column(Integer)
    band: Mapped[str] = mapped_column(String(16))
    fit: Mapped[int] = mapped_column(Integer)
    body: Mapped[str] = mapped_column(Text)


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def database_url() -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url:
        return url
    return "sqlite:///" + (DATA / "app.db").as_posix()


def init_db() -> None:
    global _ENGINE, _SESSION
    if _ENGINE is not None:
        return
    url = database_url()
    connect = {"check_same_thread": False} if url.startswith("sqlite") else {}
    _ENGINE = create_engine(url, connect_args=connect, future=True)
    _SESSION = sessionmaker(bind=_ENGINE, expire_on_commit=False, future=True)
    Base.metadata.create_all(_ENGINE)


def session():
    init_db()
    return _SESSION()


def reset_engine() -> None:
    global _ENGINE, _SESSION
    if _ENGINE is not None:
        _ENGINE.dispose()
    _ENGINE = None
    _SESSION = None


def _public(row: ProtocolRow, score: ScoreRow | None) -> dict:
    payload = json.loads(row.payload)
    body = json.loads(score.body) if score else None
    return {
        "id": row.id,
        "origin": row.origin,
        "orcid": row.orcid,
        "version": row.version,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "protocol": payload,
        "score": body,
    }


def _latest_score(db, protocol_id: str) -> ScoreRow | None:
    stmt = (
        select(ScoreRow)
        .where(ScoreRow.protocol_id == protocol_id)
        .order_by(ScoreRow.id.desc())
    )
    return db.scalars(stmt).first()


def _write_score(db, protocol_id: str, version: int, payload: dict) -> ScoreRow:
    index = load_index()
    scored = score_protocol(payload, index)
    fit = fit_score(payload, index)
    body = {"feasibility_detail": scored, "fit_detail": fit}
    row = ScoreRow(
        protocol_id=protocol_id,
        version=version,
        created_at=now(),
        feasibility=int(scored["feasibility"]),
        band=scored["band"],
        fit=int(fit["fit"]),
        body=json.dumps(body),
    )
    db.add(row)
    return row


def create_protocol(payload: dict, origin: str = "investigator", protocol_id: str | None = None) -> dict:
    init_db()
    identifier = protocol_id or ("CCT-" + uuid.uuid4().hex[:8].upper())
    stamp = now()
    with session() as db:
        row = ProtocolRow(
            id=identifier,
            created_at=stamp,
            updated_at=stamp,
            orcid=payload.get("orcid", ""),
            origin=origin,
            version=1,
            payload=json.dumps(payload),
            deleted=False,
        )
        db.add(row)
        db.add(
            VersionRow(
                protocol_id=identifier,
                version=1,
                created_at=stamp,
                payload=json.dumps(payload),
            )
        )
        score = _write_score(db, identifier, 1, payload)
        db.commit()
        db.refresh(row)
        db.refresh(score)
        return _public(row, score)


def update_protocol(protocol_id: str, payload: dict) -> dict | None:
    with session() as db:
        row = db.get(ProtocolRow, protocol_id)
        if row is None or row.deleted:
            return None
        row.version += 1
        row.updated_at = now()
        row.orcid = payload.get("orcid", row.orcid)
        row.payload = json.dumps(payload)
        db.add(
            VersionRow(
                protocol_id=protocol_id,
                version=row.version,
                created_at=row.updated_at,
                payload=json.dumps(payload),
            )
        )
        score = _write_score(db, protocol_id, row.version, payload)
        db.commit()
        db.refresh(row)
        db.refresh(score)
        return _public(row, score)


def get_protocol(protocol_id: str) -> dict | None:
    with session() as db:
        row = db.get(ProtocolRow, protocol_id)
        if row is None or row.deleted:
            return None
        return _public(row, _latest_score(db, protocol_id))


def list_protocols(gene: str | None = None, band: str | None = None) -> list[dict]:
    with session() as db:
        rows = db.scalars(
            select(ProtocolRow).where(ProtocolRow.deleted.is_(False)).order_by(ProtocolRow.created_at.desc())
        ).all()
        found = []
        for row in rows:
            score = _latest_score(db, row.id)
            item = _public(row, score)
            if gene and item["protocol"].get("gene") != gene:
                continue
            if band and (not score or score.band != band):
                continue
            found.append(item)
        return found


def delete_protocol(protocol_id: str) -> bool:
    with session() as db:
        row = db.get(ProtocolRow, protocol_id)
        if row is None:
            return False
        db.execute(delete(VersionRow).where(VersionRow.protocol_id == protocol_id))
        db.execute(delete(ScoreRow).where(ScoreRow.protocol_id == protocol_id))
        db.delete(row)
        db.commit()
        return True


def versions(protocol_id: str) -> list[dict]:
    with session() as db:
        rows = db.scalars(
            select(VersionRow).where(VersionRow.protocol_id == protocol_id).order_by(VersionRow.version.asc())
        ).all()
        return [
            {"version": row.version, "created_at": row.created_at, "protocol": json.loads(row.payload)}
            for row in rows
        ]


def seed_if_empty() -> int:
    init_db()
    with session() as db:
        existing = db.scalars(select(ProtocolRow.id).limit(1)).first()
    if existing:
        return 0
    path = DATA / "synthetic" / "protocols.json"
    if not path.exists():
        return 0
    rows = json.loads(path.read_text(encoding="utf-8"))
    count = 0
    for item in rows:
        payload = dict(item["protocol"])
        payload["rubric_band"] = item.get("rubric_band")
        payload["synthetic"] = True
        create_protocol(payload, origin="synthetic", protocol_id=item["protocol_id"])
        count += 1
    return count


def dashboard() -> dict:
    items = list_protocols()
    bands = {"low": 0, "moderate": 0, "high": 0}
    genes: dict[str, int] = {}
    fit_values = []
    feas_values = []
    for item in items:
        score = item.get("score") or {}
        detail = (score.get("feasibility_detail") or {})
        band = detail.get("band")
        if band in bands:
            bands[band] += 1
        gene = item["protocol"].get("gene", "unknown")
        genes[gene] = genes.get(gene, 0) + 1
        if detail:
            feas_values.append(detail.get("feasibility") or 0)
        fit_values.append((score.get("fit_detail") or {}).get("fit") or 0)
    mean = lambda values: round(sum(values) / len(values), 1) if values else 0
    recent = [
        {
            "id": item["id"],
            "title": item["protocol"].get("title"),
            "gene": item["protocol"].get("gene"),
            "origin": item["origin"],
            "band": (item.get("score") or {}).get("feasibility_detail", {}).get("band"),
            "feasibility": (item.get("score") or {}).get("feasibility_detail", {}).get("feasibility"),
            "fit": (item.get("score") or {}).get("fit_detail", {}).get("fit"),
        }
        for item in items[:12]
    ]
    return {
        "protocol_count": len(items),
        "by_band": bands,
        "by_gene": [{"gene": key, "count": genes[key]} for key in sorted(genes, key=genes.get, reverse=True)],
        "mean_feasibility": mean(feas_values),
        "mean_fit": mean(fit_values),
        "high_translational_risk": bands["low"],
        "recent": recent,
    }
