"""媒体资产存取与归档。"""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.ids import short_id
from app.models import MediaAsset


def media_root() -> Path:
    return settings.media_path


def url_to_path(uri: str) -> Path | None:
    """把 /media/xxx 的 URL 还原成磁盘路径。"""
    if not uri or not uri.startswith("/media/"):
        return None
    return media_root() / uri[len("/media/"):]


async def register_asset(session: AsyncSession, project_id: str, entity_type: str, entity_id: str,
                         asset_type: str, uri: str, created_by_agent: str, source_task_id: str = "",
                         approval_status: str = "PENDING", meta: dict | None = None) -> MediaAsset:
    prev = (await session.execute(
        select(MediaAsset).where(
            MediaAsset.entity_type == entity_type,
            MediaAsset.entity_id == entity_id,
            MediaAsset.asset_type == asset_type,
        ).order_by(MediaAsset.version.desc())
    )).scalars().first()
    asset = MediaAsset(
        id=short_id("ASSET", 12), project_id=project_id, entity_type=entity_type,
        entity_id=entity_id, asset_type=asset_type, storage_uri=uri,
        version=(prev.version + 1) if prev else 1,
        created_by_agent=created_by_agent, source_task_id=source_task_id,
        approval_status=approval_status, meta=meta or {},
    )
    session.add(asset)
    return asset


async def write_text(rel_path: str, content: str) -> str:
    path = media_root() / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return f"/media/{rel_path}"
