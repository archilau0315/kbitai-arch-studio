"""画布依赖连线：类型化端口、连接校验与循环检测。

只回答“哪一步依赖哪一步的什么成果”，不改工作台执行顺序，也不写任何成果文件。
九步流程自带的主线依赖是只读的；用户额外加的依赖存 `studio/links.json`，可随时断开。
"""
from __future__ import annotations

import threading
import uuid
from pathlib import Path

from . import board_nodes, projects
from .store import now_text, read_json, write_json

_LOCK = threading.RLock()
LINKS_REL = "studio/links.json"

# 端口数据类型（编号 → 中文名）：报错、检查器与自检都读这一份，避免两处各写一套
PORT_LABEL = {
    "brief": "任务书",
    "analysis": "任务解读",
    "strategy": "设计策略",
    "direction": "设计方向",
    "scheme": "方案比选",
    "drawing": "图纸成果",
    "film": "演示视频",
    "report": "汇报文件",
    "canvas": "画布成果",
}

# 九步各自能接什么、能产出什么；in 里多给一类，是允许“拿上一版再来一遍”
STEP_PORTS = {
    "parse": {"in": ["brief"], "out": "analysis"},
    "strategy": {"in": ["analysis"], "out": "strategy"},
    "workshop": {"in": ["strategy", "scheme"], "out": "direction"},
    "design": {"in": ["direction", "scheme"], "out": "scheme"},
    "draw": {"in": ["scheme"], "out": "drawing"},
    "film": {"in": ["scheme"], "out": "film"},
    "present": {"in": ["scheme", "drawing", "film"], "out": "report"},
    "canvas": {"in": ["scheme", "drawing", "report"], "out": "canvas"},
    "check": {"in": ["report", "drawing", "canvas"], "out": ""},
}

# 流程自带的主线依赖：(上游步骤, 下游步骤, 传下去的成果类型)。只读，不能删。
BASE_LINKS = [
    ("parse", "strategy", "analysis"),
    ("strategy", "workshop", "strategy"),
    ("workshop", "design", "direction"),
    ("design", "draw", "scheme"),
    ("design", "film", "scheme"),
    ("design", "present", "scheme"),
    ("draw", "present", "drawing"),
    ("present", "canvas", "report"),
    ("present", "check", "report"),
    ("canvas", "check", "canvas"),
]


def _root(project_id: str) -> Path:
    return projects.project_root(project_id)


def _load(root: Path) -> list[dict]:
    data = read_json(root / LINKS_REL, None)
    if isinstance(data, dict) and isinstance(data.get("links"), list):
        return [c for c in data["links"] if isinstance(c, dict)]
    return []


def _save(root: Path, links: list[dict]) -> None:
    write_json(root / LINKS_REL, {"links": links, "updated_at": now_text()})


def node_id(step_id: str) -> str:
    return f"step:{step_id}"


def _step_of(value: str) -> str:
    text = str(value or "").strip()
    return text[5:] if text.startswith("step:") else text


def _steps(project_id: str) -> list[dict]:
    """当前项目的步骤节点（只读投影，拿标题与顺序）。"""
    nodes = board_nodes.project_nodes(project_id).get("nodes") or []
    return [n for n in nodes if n.get("kind") == "step"]


def _base_edges(steps: list[dict]) -> list[dict]:
    alive = {_step_of(n.get("id")) for n in steps}
    out = []
    for src, dst, kind in BASE_LINKS:
        if src in alive and dst in alive:
            out.append({
                "id": f"flow:{src}-{dst}",
                "from": node_id(src), "to": node_id(dst),
                "type": kind, "type_label": PORT_LABEL.get(kind, kind),
                "fixed": True,
            })
    return out


def _reaches(links: list[dict], start: str, target: str) -> bool:
    """从 start 顺着连线能不能走到 target（用来判断会不会成环）。"""
    stack, seen = [start], set()
    while stack:
        cur = stack.pop()
        if cur == target:
            return True
        if cur in seen:
            continue
        seen.add(cur)
        stack.extend(e["to"] for e in links if e.get("from") == cur)
    return False


def _port_out(step_id: str) -> str:
    return str((STEP_PORTS.get(step_id) or {}).get("out") or "")


def _port_in(step_id: str) -> list[str]:
    return list((STEP_PORTS.get(step_id) or {}).get("in") or [])


def graph(project_id: str) -> dict:
    """连图数据：节点端口 + 全部连线（流程自带 + 用户额外）。"""
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    steps = _steps(project_id)
    alive = {node_id(_step_of(n.get("id"))) for n in steps}
    with _LOCK:
        custom = [c for c in _load(root) if c.get("from") in alive and c.get("to") in alive]
    links = _base_edges(steps) + custom
    nodes = []
    for n in steps:
        sid = _step_of(n.get("id"))
        out_type = _port_out(sid)
        nodes.append({
            "id": node_id(sid),
            "ref": sid,
            "title": str(n.get("title") or sid),
            "order": int(n.get("order") or 0),
            "ports": {
                "in": [{"id": t, "label": PORT_LABEL.get(t, t)} for t in _port_in(sid)],
                "out": {"id": out_type, "label": PORT_LABEL.get(out_type, "")} if out_type else None,
            },
            "extra": len([c for c in custom if c.get("to") == node_id(sid)]),
        })
    return {"nodes": nodes, "links": links, "types": PORT_LABEL}


def downstream(project_id: str, step_id: str) -> list[str]:
    """选中这一步 + 沿连线能走到的所有下游，按流程顺序返回。

    只负责算范围，不决定怎么跑；执行仍交给任务队列，确认点照常停下。
    """
    data = graph(project_id)
    order = {n["ref"]: n["order"] for n in data["nodes"]}
    if step_id not in order:
        raise ValueError("这一步不在当前项目的流程里，请刷新后重试")
    edges = [(l["from"], l["to"]) for l in data["links"]]
    seen = {step_id}
    stack = [node_id(step_id)]
    while stack:
        cur = stack.pop()
        for src, dst in edges:
            if src == cur:
                sid = _step_of(dst)
                if sid not in seen:
                    seen.add(sid)
                    stack.append(dst)
    return sorted(seen, key=lambda s: order.get(s, 99))


def add_link(project_id: str, from_node: str, to_node: str) -> dict:
    """加一条依赖：先查节点、再查类型、最后查会不会成环，任何一项不过都给可读的原因。"""
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    steps = _steps(project_id)
    titles = {_step_of(n.get("id")): str(n.get("title") or "") for n in steps}
    src, dst = _step_of(from_node), _step_of(to_node)
    if src not in titles or dst not in titles:
        raise ValueError("这两个步骤不在同一个项目里，请刷新后重试")
    if src == dst:
        raise ValueError("不能把一步连到它自己")
    out_type = _port_out(src)
    if not out_type:
        raise ValueError(f"「{titles[src]}」这一步没有成果可以传给下一步，接不过去")
    need = _port_in(dst)
    if out_type not in need:
        need_text = "、".join(PORT_LABEL.get(t, t) for t in need) or "（不接受上游成果）"
        raise ValueError(
            f"接不上：「{titles[src]}」产出的是「{PORT_LABEL.get(out_type, out_type)}」，"
            f"「{titles[dst]}」需要的是「{need_text}」。")
    with _LOCK:
        custom = _load(root)
        existing = _base_edges(steps) + custom
        if any(e["from"] == node_id(src) and e["to"] == node_id(dst) for e in existing):
            raise ValueError("这两步之间已经有这条连线了")
        probe = existing + [{"from": node_id(src), "to": node_id(dst)}]
        if _reaches(probe, node_id(dst), node_id(src)):
            raise ValueError(
                f"连不了：接上之后会形成循环依赖（「{titles[src]}」→「{titles[dst]}」→ … →「{titles[src]}」），"
                "流程就分不清先后了。请先断开旧的连线。")
        link = {
            "id": "ln" + uuid.uuid4().hex[:8],
            "from": node_id(src), "to": node_id(dst),
            "type": out_type, "type_label": PORT_LABEL.get(out_type, out_type),
            "fixed": False, "at": now_text(),
        }
        custom.append(link)
        _save(root, custom)
    out = graph(project_id)
    out["link"] = link
    return out


def remove_link(project_id: str, link_id: str) -> dict:
    """断开一条额外依赖；流程自带的不能删。"""
    root = _root(project_id)
    if not root.exists():
        raise ValueError("项目不存在")
    lid = str(link_id or "").strip()
    if lid.startswith("flow:"):
        raise ValueError("这是九步流程自带的依赖，不能断；只能删您自己加的")
    with _LOCK:
        custom = _load(root)
        keep = [c for c in custom if c.get("id") != lid]
        if len(keep) == len(custom):
            raise ValueError("这条连线已经不存在了，请刷新后重试")
        _save(root, keep)
    return graph(project_id)
