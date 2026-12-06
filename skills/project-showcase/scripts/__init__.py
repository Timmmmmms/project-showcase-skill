"""project-showcase 脚本引擎包。

提供仓库资产探针、Showcase Spec 校验门禁与单文件/静态站点双模编译器。
全部基于 Python 3.10+ 标准库实现，无任何第三方依赖。
"""

from .schema_defs import (
    IMAGE_MIME_MAP,
    SCHEMA_VERSION,
    VALID_ASSET_KINDS,
    VALID_COLOR_MODES,
    VALID_SECTION_TYPES,
    VALID_THEMES,
)

__all__ = [
    "SCHEMA_VERSION",
    "VALID_THEMES",
    "VALID_COLOR_MODES",
    "VALID_SECTION_TYPES",
    "VALID_ASSET_KINDS",
    "IMAGE_MIME_MAP",
]
