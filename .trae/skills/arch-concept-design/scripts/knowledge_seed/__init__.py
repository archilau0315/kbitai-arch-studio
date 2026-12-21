"""内置建筑设计知识库种子：规范要点、原理、类型、案例、材料、气候、汇报与复盘。"""
from __future__ import annotations

from .regulation import ENTRIES as _REGULATION
from .principle import ENTRIES as _PRINCIPLE
from .typology import ENTRIES as _TYPOLOGY
from .cases import ENTRIES as _CASE
from .materials import ENTRIES as _MATERIAL
from .climate import ENTRIES as _CLIMATE
from .presentation import ENTRIES as _PRESENTATION
from .lessons import ENTRIES as _LESSON

SEED_ENTRIES: list[dict] = [
    *_REGULATION,  # 规范标准
    *_PRINCIPLE,  # 设计原理
    *_TYPOLOGY,  # 类型策略
    *_CASE,  # 案例参考
    *_MATERIAL,  # 材料构造
    *_CLIMATE,  # 气候地域
    *_PRESENTATION,  # 表达汇报
    *_LESSON,  # 经验复盘
]
