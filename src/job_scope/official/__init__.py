"""公司官网 / 官方招聘系统核验层。"""

from .registry import OFFICIAL_REGISTRY, match_registry, registry_public
from .service import refresh_official_for_project, sync_registry_sources

__all__ = [
    "OFFICIAL_REGISTRY", "match_registry", "registry_public",
    "refresh_official_for_project", "sync_registry_sources",
]

