"""本地工作室 HTTP 服务（仅监听本机 127.0.0.1，标准库实现）。"""
from __future__ import annotations

import json
import mimetypes
import re
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import __version__, aigen, backup, board, board_arrows, board_assets, board_candidate, board_groups, board_history, board_links, board_output, board_redraw, board_receipt, board_refcard, board_skill, board_template, board_tpldraft, board_zoom, brand, chat, doctor, inbox, intents, kb_auto, kb_batch, kbimages, kbfolders, knowledge, minutes, models, overrides, plugins, projects, refcards, rerun_impact, rerun_snapshot, roles, router, skillfactory, skills, step_run, tasks, templates, vision, webimport
from .paths import DEFAULT_PORT, HOST, PROJECTS_DIR, WEB_DIR, WORKSPACE_ROOT

# Windows 的注册表常把 .js 认成 text/plain，浏览器会拒绝加载 ES 模块，这里显式指定
STATIC_CTYPES = {
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".html": "text/html",
    ".json": "application/json",
    ".svg": "image/svg+xml",
}


class StudioHandler(BaseHTTPRequestHandler):
    server_version = "KbitAIStudio/0.1"

    def log_message(self, fmt, *args):  # 保持控制台清爽，只记录关键错误
        return

    # ---------- 基础输出 ----------
    def _send(self, status: int, body: bytes, ctype: str, extra: dict | None = None):
        self._status = status
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, status: int = 200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(status, data, "application/json; charset=utf-8")

    def _err(self, msg: str, status: int = 400):
        self._json({"ok": False, "error": str(msg)}, status)

    def _body(self) -> dict:
        try:
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n else b""
            data = json.loads(raw.decode("utf-8")) if raw else {}
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    # ---------- 画布操作历史：改动成功才记一步，撤销时整份还原 ----------
    def _snap_board_write(self, method: str, parts: list[str]):
        if method not in ("POST", "DELETE") or len(parts) < 4:
            return None
        if parts[0] != "projects" or parts[2] != "board":
            return None
        try:
            return {"pid": parts[1], "path": "/".join(parts[3:]),
                    "snap": board_history.snapshot(parts[1])}
        except Exception:  # noqa: BLE001
            return None

    def _snap_board_done(self, snap) -> None:
        if not snap or getattr(self, "_status", 0) != 200:
            return
        try:
            board_history.record(snap["pid"], board_history.label_of("POST", snap["path"]), snap["snap"])
        except Exception:  # noqa: BLE001
            pass  # 记历史失败不影响主流程

    # ---------- 路由 ----------
    def do_GET(self):
        self._handle("GET")

    def do_HEAD(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_DELETE(self):
        self._handle("DELETE")

    def _handle(self, method: str):
        parsed = urlparse(self.path)
        path = parsed.path
        parts = [unquote(p) for p in path.split("/") if p]
        try:
            if path in ("/", "/index.html"):
                return self._serve_static("index.html")
            if parts[:1] == ["static"] and len(parts) == 2:
                return self._serve_static(parts[1])
            if parts[:1] == ["files"] and len(parts) >= 3:
                return self._serve_project_file(parts[1], parts[2:])
            if parts[:1] == ["kb-images"] and len(parts) == 2:
                img_path = kbimages.image_path(parts[1])
                if not img_path:
                    return self._err("图片不存在", 404)
                return self._send(200, img_path.read_bytes(), "image/jpeg", {"Cache-Control": "max-age=3600"})
            if parts == ["brand", "logo"] and method == "GET":
                logo = brand.logo_path()
                if not logo:
                    return self._err("尚未设置自定义 Logo", 404)
                return self._send(200, logo.read_bytes(), brand.mime_of(logo), {"Cache-Control": "max-age=300"})
            if parts[:1] == ["api"]:
                snap = self._snap_board_write(method, parts[1:])
                self._api(method, parts[1:])
                self._snap_board_done(snap)
                return
            return self._err("页面不存在", 404)
        except ValueError as exc:
            return self._err(str(exc), 400)
        except FileNotFoundError:
            return self._err("文件不存在", 404)
        except Exception as exc:  # noqa: BLE001
            return self._err(f"服务出错：{exc}", 500)

    def _api(self, method: str, parts: list[str]):
        if parts == ["health"] and method == "GET":
            return self._json({"ok": True, "name": "KbitAI Studio", "version": __version__, "stage": "阶段1·底座与模型网关"})
        if parts == ["plugins"] and method == "GET":
            return self._json({"ok": True, "plugins": plugins.list_plugins()})
        if len(parts) == 3 and parts[0] == "plugins" and parts[2] == "toggle" and method == "POST":
            body = self._body()
            return self._json({"ok": True, **plugins.set_enabled(parts[1], bool(body.get("enabled")))})
        if len(parts) == 3 and parts[0] == "plugins" and parts[2] == "run" and method == "POST":
            body = self._body()
            return self._json({"ok": True, "run": plugins.run_plugin(parts[1], str(body.get("project_id") or ""))})
        if parts == ["doctor"] and method == "GET":
            return self._json({"ok": True, **doctor.run_doctor()})
        if parts == ["inbox"] and method == "GET":
            return self._json({"ok": True, **inbox.snapshot()})
        if parts == ["skills"] and method == "GET":
            return self._json({"ok": True, "skills": skills.list_skills()})
        if parts == ["sample-brief"] and method == "GET":
            return self._json({"ok": True, "text": projects.sample_brief_text()})
        if parts == ["roles"] and method == "GET":
            return self._json({"ok": True, "roles": roles.list_roles()})
        if parts == ["route"] and method == "POST":
            body = self._body()
            text = str(body.get("text") or "").strip()
            if not text:
                raise ValueError("请先写下问题或修改要求")
            if len(text) > 1500:
                raise ValueError("单次输入请控制在 1500 字以内")
            sel = body.get("selection") if isinstance(body.get("selection"), dict) else None
            return self._json({"ok": True, "route": router.route(text, bool(body.get("pending")), sel, str(body.get("action") or ""))})

        if parts == ["brand"] and method == "GET":
            return self._json({"ok": True, **brand.get_state()})
        if parts == ["brand", "logo"]:
            if method == "POST":
                return self._json({"ok": True, **brand.save_logo(self._body().get("data"))})
            if method == "DELETE":
                return self._json({"ok": True, **brand.reset_logo()})

        if parts == ["projects"]:
            if method == "GET":
                return self._json({"ok": True, "projects": projects.list_projects()})
            if method == "POST":
                return self._json({"ok": True, "project": projects.create_project(self._body())})

        if len(parts) == 2 and parts[0] == "projects" and method in ("GET", "DELETE"):
            pid = parts[1]
            if method == "DELETE":
                return self._json({"ok": True, **projects.delete_project(pid)})
            detail = projects.get_project(pid)
            detail["active_task"] = tasks.active_task_for_project(pid)
            return self._json({"ok": True, "project": detail})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "confirm-final" and method == "POST":
            pid = parts[1]
            return self._json({"ok": True, "project": projects.confirm_final(pid)})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "start" and method == "POST":
            pid = parts[1]
            task = tasks.start_task(pid, self._body())
            return self._json({"ok": True, "task": task})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "steps" and parts[4] == "rerun-impact" and method == "GET":
            return self._json({"ok": True, **rerun_impact.impact(parts[1], parts[3])})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "steps" and parts[4] == "rerun-snapshots" and method == "GET":
            return self._json({"ok": True, "items": rerun_snapshot.list_snapshots(parts[1], parts[3])})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "rerun-snapshots" and parts[4] == "restore" and method == "POST":
            return self._json({"ok": True, **rerun_snapshot.restore(parts[1], parts[3])})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "steps" and parts[4] == "rerun" and method == "POST":
            task = tasks.start_step(parts[1], parts[3], self._body())
            return self._json({"ok": True, "task": task})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "steps" and parts[4] == "downstream" and method == "POST":
            task = tasks.start_downstream(parts[1], parts[3], self._body())
            return self._json({"ok": True, "task": task})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "steps" and parts[4] == "to-canvas" and method == "POST":
            result = step_run.push_to_canvas(parts[1], parts[3])
            return self._json({"ok": True, "card": result.get("card")})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "chat":
            pid = parts[1]
            if method == "GET":
                return self._json({"ok": True, **chat.load_messages(pid)})
            if method == "POST":
                body = self._body()
                out = chat.send_message(pid, str(body.get("role_id") or "assistant"), str(body.get("text") or ""))
                return self._json({"ok": True, **out})
        if parts == ["templates"] and method == "GET":
            return self._json({"ok": True, **templates.get_state()})
        if parts == ["templates", "analyze"] and method == "POST":
            body = self._body()
            return self._json({"ok": True, **templates.analyze_template(
                str(body.get("image_data") or ""), str(body.get("filename") or ""), str(body.get("name") or ""))})
        if len(parts) == 3 and parts[:2] == ["templates", "drafts"]:
            if method == "POST":
                return self._json({"ok": True, **templates.update_draft(parts[2], self._body())})
            if method == "DELETE":
                return self._json({"ok": True, **templates.discard_draft(parts[2])})
        if len(parts) == 4 and parts[0] == "templates" and parts[1] == "drafts" and parts[3] == "confirm" and method == "POST":
            return self._json({"ok": True, **templates.confirm_draft(parts[2], self._body())})
        if len(parts) == 3 and parts[:2] == ["templates", "confirmed"]:
            if method == "POST":
                return self._json({"ok": True, **templates.update_confirmed(parts[2], self._body())})
            if method == "DELETE":
                return self._json({"ok": True, **templates.delete_confirmed(parts[2])})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "visual-assets" and method == "GET":
            return self._json({"ok": True, "items": templates.list_visual_assets(parts[1])})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "template-apps":
            if method == "GET":
                return self._json({"ok": True, "items": templates.list_apps(parts[1])})
            if method == "POST":
                body = self._body()
                title = str(body.get("title") or "")
                subtitle = str(body.get("subtitle") or "")
                notes = body.get("notes") or ""
                if isinstance(body.get("source_rels"), list):
                    return self._json({"ok": True, **templates.apply_batch(
                        parts[1], str(body.get("template_id") or ""), body.get("source_rels") or [],
                        title, subtitle, notes)})
                return self._json({"ok": True, **templates.apply_template(
                    parts[1], str(body.get("template_id") or ""), str(body.get("source_rel") or ""),
                    title, subtitle, notes)})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "template-apps":
            if method == "POST":
                return self._json({"ok": True, **templates.confirm_app(parts[1], parts[3])})
            if method == "DELETE":
                return self._json({"ok": True, **templates.delete_app(parts[1], parts[3])})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "board" and method == "GET":
            return self._json({"ok": True, **board.board_view(parts[1])})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and method == "POST":
            body = self._body()
            return self._json({"ok": True, **board.add_opinion(
                parts[1], str(body.get("text") or ""), str(body.get("role_id") or ""), body.get("x", 120), body.get("y", 120),
                str(body.get("ref_rel") or ""), str(body.get("ref_title") or ""), body.get("reference_ids"),
                bool(body.get("as_constraint")), body.get("region"), str(body.get("region_of") or ""))})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "arrows":
            if method == "GET":
                return self._json({"ok": True, "arrows": board_arrows.list_arrows(parts[1])})
            if method == "POST":
                body = self._body()
                return self._json({"ok": True, **board_arrows.add_arrow(
                    parts[1], str(body.get("from_id") or ""), str(body.get("to_id") or ""),
                    str(body.get("label") or ""))})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "arrows" and method == "DELETE":
            return self._json({"ok": True, **board_arrows.delete_arrow(parts[1], parts[4])})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "layout" and method == "POST":
            return self._json({"ok": True, **board.layout_now(parts[1])})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "images" and method == "POST":
            body = self._body()
            return self._json({"ok": True, **board.add_image_cards(
                parts[1], body.get("source_rels") or [], str(body.get("title") or ""))})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "positions" and method == "POST":
            return self._json({"ok": True, **board.save_positions(parts[1], self._body().get("positions") or {})})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "groups" and method == "POST":
            body = self._body()
            return self._json({"ok": True, **board_groups.create_group(
                parts[1], body.get("ids") or [], str(body.get("title") or ""), body.get("box") or {})})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "groups" and method == "POST":
            return self._json({"ok": True, **board_groups.set_collapsed(
                parts[1], parts[4], bool(self._body().get("collapsed")))})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "groups" and method == "DELETE":
            return self._json({"ok": True, **board_groups.delete_group(parts[1], parts[4])})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and parts[5] == "zoom" and method == "POST":
            body = self._body()
            return self._json({"ok": True, **board_zoom.create_zoom(
                parts[1], parts[4], body.get("region"), str(body.get("title") or ""))})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "board-history" and method == "GET":
            return self._json({"ok": True, "history": board_history.state(parts[1])})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "board-history" and method == "POST":
            if parts[3] == "undo":
                return self._json({"ok": True, **board_history.undo(parts[1])})
            if parts[3] == "redo":
                return self._json({"ok": True, **board_history.redo(parts[1])})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and parts[5] == "redraw" and method == "POST":
            body = self._body()
            return self._json({"ok": True, **board_redraw.create_redraw(
                parts[1], parts[4], body.get("region"), str(body.get("prompt") or ""))})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and parts[5] == "receipt" and method == "POST":
            return self._json({"ok": True, **board_receipt.make_receipt(parts[1], parts[4])})
        if len(parts) == 7 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and parts[5] == "receipt" and parts[6] == "confirm" and method == "POST":
            return self._json({"ok": True, **board_receipt.confirm_receipt(
                parts[1], parts[4], self._body().get("fields"))})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and parts[5] == "ask" and method == "POST":
            return self._json({"ok": True, **board.ask_ai(parts[1], parts[4])})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and parts[5] == "candidates" and method == "POST":
            return self._json({"ok": True, **board_candidate.add_candidate(
                parts[1], parts[4], str(self._body().get("text") or ""))})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "candidates" and method == "POST":
            if parts[5] == "adopt":
                return self._json({"ok": True, **board_candidate.adopt(parts[1], parts[4])})
            if parts[5] == "drop":
                return self._json({"ok": True, **board_candidate.drop(parts[1], parts[4])})
            if parts[5] == "apply":
                return self._json({"ok": True, **board_candidate.apply_to_step(
                    parts[1], parts[4], str(self._body().get("step_id") or ""))})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "outputs":
            if method == "GET":
                return self._json({"ok": True, **board_output.list_outputs(parts[1])})
            if method == "POST":
                body = self._body()
                return self._json({"ok": True, **board_output.add_output_card(
                    parts[1], str(body.get("key") or ""), body.get("x"), body.get("y"))})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "outputs" \
                and parts[5] == "export" and method == "GET":
            name = ""
            for pair in urlparse(self.path).query.split("&"):
                if pair.startswith("name="):
                    name = unquote(pair[5:])
            return self._json({"ok": True, **board_output.export_html(parts[1], parts[4], name)})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "refcards":
            if method == "GET":
                return self._json({"ok": True, **board_refcard.list_refcards(parts[1])})
            if method == "POST":
                body = self._body()
                images = body.get("images")
                if isinstance(images, list) and images:
                    return self._json({"ok": True, "batch": True, **board_refcard.analyze_batch(
                        parts[1], images, str(body.get("kind") or "参考图"), str(body.get("notes") or ""))})
                return self._json({"ok": True, **board_refcard.analyze_and_attach(
                    parts[1], str(body.get("image_data") or ""), str(body.get("filename") or ""),
                    str(body.get("kind") or "参考图"), str(body.get("title") or ""),
                    str(body.get("notes") or ""), body.get("x"), body.get("y"),
                    bool(body.get("manual")))})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "refcards":
            pid, rid, action = parts[1], parts[4], parts[5]
            if action == "attach" and method == "POST":
                body = self._body()
                return self._json({"ok": True, **board_refcard.attach(pid, rid, body.get("x"), body.get("y"))})
            if action == "update" and method == "POST":
                return self._json({"ok": True, **board_refcard.update_refcard(pid, rid, self._body())})
            if action == "confirm" and method == "POST":
                return self._json({"ok": True, **board_refcard.confirm_refcard(pid, rid, self._body())})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "tpldrafts":
            if method == "GET":
                return self._json({"ok": True, **board_tpldraft.list_tpldrafts(parts[1])})
            if method == "POST":
                body = self._body()
                images = body.get("images")
                if isinstance(images, list) and images:
                    return self._json({"ok": True, "batch": True, **board_tpldraft.analyze_batch(
                        parts[1], images, str(body.get("name") or ""))})
                return self._json({"ok": True, **board_tpldraft.analyze_and_attach(
                    parts[1], str(body.get("image_data") or ""), str(body.get("filename") or ""),
                    str(body.get("name") or ""), body.get("x"), body.get("y"))})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "tpldrafts":
            pid, tid, action = parts[1], parts[4], parts[5]
            if action == "attach" and method == "POST":
                body = self._body()
                return self._json({"ok": True, **board_tpldraft.attach(pid, tid, body.get("x"), body.get("y"))})
            if action == "confirm" and method == "POST":
                return self._json({"ok": True, **board_tpldraft.confirm_tpldraft(pid, tid)})
            if action == "discard" and method == "POST":
                return self._json({"ok": True, **board_tpldraft.discard_tpldraft(pid, tid)})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "reference" and method == "POST":
            body = self._body()
            return self._json({"ok": True, **board.add_reference_card(
                parts[1], str(body.get("kind") or ""), str(body.get("ref_id") or ""),
                str(body.get("title") or ""), str(body.get("text") or ""), body.get("x"), body.get("y"))})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and parts[5] == "lineage" and method == "GET":
            return self._json({"ok": True, **board_candidate.lineage(parts[1], parts[4])})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "compare" and method == "POST":
            return self._json({"ok": True, **board_candidate.compare(parts[1], self._body().get("ids") or [])})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and parts[5] == "merge-plan" and method == "GET":
            query = urlparse(self.path).query
            other = dict(pair.split("=", 1) for pair in query.split("&") if "=" in pair).get("other", "")
            return self._json({"ok": True, **board_candidate.merge_plan(parts[1], parts[4], unquote(other))})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and parts[5] == "merge" and method == "POST":
            body = self._body()
            return self._json({"ok": True, **board_candidate.merge(
                parts[1], parts[4], str(body.get("other_id") or ""), body.get("lines") or [])})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and parts[5] == "dispatch" and method == "POST":
            body = self._body()
            return self._json({"ok": True, **board.dispatch_note(parts[1], parts[4], str(body.get("step_id") or ""))})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and parts[5] == "undispatch" and method == "POST":
            return self._json({"ok": True, **board.undispatch_note(parts[1], parts[4])})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and parts[5] == "to-intent" and method == "POST":
            return self._json({"ok": True, **board.to_intent(parts[1], parts[4])})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "step-notes" and method == "GET":
            return self._json({"ok": True, "notes": board.step_notes(parts[1])})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "step-runs" and method == "GET":
            return self._json({"ok": True, "runs": step_run.summaries(parts[1]), "stale": step_run.stale(parts[1])})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "links" and method == "POST":
            body = self._body()
            return self._json({"ok": True, **board_links.add_link(
                parts[1], str(body.get("from") or ""), str(body.get("to") or ""))})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "links" and method == "DELETE":
            return self._json({"ok": True, **board_links.remove_link(parts[1], parts[3])})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "plugins" and parts[5] == "run" and method == "POST":
            body = self._body()
            run = plugins.run_plugin(parts[4], parts[1])
            return self._json({"ok": True, "run": run, **board.add_plugin_result(
                parts[1], run, source_id=str(body.get("source_id") or ""))})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards" and method == "POST":
            if parts[5] == "template-run":
                body = self._body()
                return self._json({"ok": True, **board_template.run_template(
                    parts[1], parts[4], str(body.get("source_rel") or ""), str(body.get("title") or ""),
                    str(body.get("subtitle") or ""), body.get("notes") or "")})
            if parts[5] == "template-confirm":
                return self._json({"ok": True, **board_template.confirm_result(parts[1], parts[4])})
            if parts[5] == "skill-run":
                return self._json({"ok": True, **board_skill.run_skill(parts[1], parts[4])})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "board" and parts[3] == "cards":
            if method == "POST":
                return self._json({"ok": True, **board.update_card(parts[1], parts[4], self._body())})
            if method == "DELETE":
                return self._json({"ok": True, **board.delete_card(parts[1], parts[4])})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "refcards":
            if method == "GET":
                return self._json({"ok": True, "items": refcards.list_cards(parts[1])})
            if method == "POST":
                body = self._body()
                return self._json({"ok": True, **refcards.analyze_card(
                    parts[1], str(body.get("image_data") or ""), str(body.get("filename") or ""),
                    str(body.get("kind") or "参考图"), str(body.get("title") or ""), str(body.get("notes") or ""))})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "refcards":
            pid, cid = parts[1], parts[3]
            if method == "POST":
                return self._json({"ok": True, **refcards.update_card(pid, cid, self._body())})
            if method == "DELETE":
                return self._json({"ok": True, **refcards.delete_card(pid, cid)})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "refcards" and parts[4] == "confirm" and method == "POST":
            return self._json({"ok": True, **refcards.confirm_card(parts[1], parts[3], self._body())})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "ai-images":
            if method == "GET":
                return self._json({"ok": True, "items": aigen.list_images(parts[1])})
            if method == "POST":
                body = self._body()
                return self._json({"ok": True, **aigen.generate(
                    parts[1], str(body.get("prompt") or ""), str(body.get("size") or "1024x1024"),
                    str(body.get("note") or ""))})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "ai-images" and parts[4] == "confirm" and method == "POST":
            return self._json({"ok": True, **aigen.confirm_image(parts[1], parts[3])})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "ai-images" and method == "DELETE":
            return self._json({"ok": True, **aigen.delete_image(parts[1], parts[3])})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "overrides" and method == "GET":
            return self._json({"ok": True, "items": overrides.list_items(parts[1])})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "overrides":
            pid, key = parts[1], parts[3]
            if method == "GET":
                return self._json({"ok": True, "item": overrides.get_item(pid, key)})
            if method == "POST":
                body = self._body()
                return self._json({"ok": True, "item": overrides.save_override(
                    pid, key, str(body.get("content") or ""), str(body.get("note") or ""))})
            if method == "DELETE":
                return self._json({"ok": True, "item": overrides.revert_override(pid, key)})
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "overrides" and parts[4] == "history" and method == "GET":
            return self._json({"ok": True, "items": overrides.list_history(parts[1], parts[3])})
        if len(parts) == 6 and parts[0] == "projects" and parts[2] == "overrides" and parts[4] == "history":
            pid, key, hid = parts[1], parts[3], parts[5]
            if method == "GET":
                return self._json({"ok": True, "content": overrides.read_history(pid, key, hid)})
            if method == "POST":
                return self._json({"ok": True, "item": overrides.restore_history(pid, key, hid)})
        if parts == ["backups"]:
            if method == "GET":
                return self._json({"ok": True, "items": backup.list_backups()})
            if method == "POST":
                return self._json({"ok": True, "item": backup.create(str(self._body().get("note") or ""))})
        if len(parts) == 3 and parts[0] == "backups" and parts[2] == "restore" and method == "POST":
            return self._json({"ok": True, **backup.restore(parts[1])})
        if len(parts) == 2 and parts[0] == "backups" and method == "DELETE":
            return self._json({"ok": True, **backup.delete(parts[1])})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "intents":
            if method == "GET":
                return self._json({"ok": True, "items": intents.list_intents(parts[1])})
            if method == "POST":
                body = self._body()
                return self._json({"ok": True, "items": intents.add_intent(parts[1], str(body.get("text") or ""))})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "intents" and method == "DELETE":
            return self._json({"ok": True, "items": intents.delete_intent(parts[1], parts[3])})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "vision" and method == "POST":
            body = self._body()
            out = vision.analyze_image(
                parts[1], str(body.get("role_id") or "assistant"),
                str(body.get("image_data") or ""), str(body.get("filename") or ""),
                str(body.get("question") or ""),
            )
            return self._json({"ok": True, **out})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "minutes" and method == "GET":
            return self._json({"ok": True, **minutes.get_state(parts[1])})
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "minutes" and method == "POST":
            pid, action = parts[1], parts[3]
            body = self._body()
            if action == "generate":
                return self._json({"ok": True, "state": minutes.generate_draft(pid)})
            if action == "draft":
                return self._json({"ok": True, "state": minutes.save_draft(pid, str(body.get("content") or ""))})
            if action == "confirm":
                return self._json({"ok": True, "state": minutes.confirm_draft(pid, str(body.get("content") or ""))})

        if len(parts) == 2 and parts[0] == "tasks" and method == "GET":
            task = tasks.get_task(parts[1])
            if not task:
                return self._err("任务不存在", 404)
            return self._json({"ok": True, "task": task})
        if len(parts) == 3 and parts[0] == "tasks" and method == "POST":
            tid, action = parts[1], parts[2]
            body = self._body()
            if action == "confirm":
                return self._json({"ok": True, "task": tasks.approve_task(tid, str(body.get("comment") or "").strip())})
            if action == "reject":
                return self._json({"ok": True, "task": tasks.reject_task(tid, str(body.get("comment") or "").strip())})
            if action == "cancel":
                return self._json({"ok": True, "task": tasks.cancel_task(tid)})
            if action == "resume":
                return self._json({"ok": True, "task": tasks.resume_task(tid)})

        if parts == ["board-assets"] and method == "GET":
            return self._json({"ok": True, **board_assets.board_assets()})
        if parts == ["kb"] and method == "GET":
            return self._json({"ok": True, **knowledge.get_state()})
        if parts == ["kb", "entries"] and method == "POST":
            return self._json({"ok": True, **knowledge.add_entry(self._body())})
        if parts == ["kb", "folders"] and method == "POST":
            body = self._body()
            folder = kbfolders.create_folder(str(body.get("name") or ""), str(body.get("parent_id") or ""))
            return self._json({"ok": True, "folder": folder, **knowledge.get_state()})
        if len(parts) == 3 and parts[:2] == ["kb", "folders"]:
            if method == "POST":
                folder = kbfolders.rename_folder(parts[2], str(self._body().get("name") or ""))
                return self._json({"ok": True, "folder": folder, **knowledge.get_state()})
            if method == "DELETE":
                removed = kbfolders.delete_folder(parts[2])
                return self._json({"ok": True, **removed, **knowledge.get_state()})
        if parts == ["kb", "entries", "revoke"] and method == "POST":
            return self._json({"ok": True, **kb_auto.revoke(self._body().get("ids") or [])})
        if len(parts) == 3 and parts[0] == "kb" and parts[1] == "entries":
            if method == "POST":
                return self._json({"ok": True, **knowledge.update_entry(parts[2], self._body())})
            if method == "DELETE":
                return self._json({"ok": True, **knowledge.delete_entry(parts[2])})
        if parts == ["kb", "parse-file"] and method == "POST":
            body = self._body()
            return self._json({"ok": True, **knowledge.parse_file(
                str(body.get("filename") or ""), str(body.get("file_data") or ""))})
        if parts == ["kb", "from-url"] and method == "POST":
            return self._json({"ok": True, **webimport.fetch(str(self._body().get("url") or ""))})
        if parts == ["kb", "drafts", "extract"] and method == "POST":
            body = self._body()
            return self._json({"ok": True, **kb_auto.intake(
                str(body.get("text") or ""), str(body.get("source_name") or ""),
                str(body.get("folder_id") or ""), bool(body.get("drafts_only")))})
        if parts == ["kb", "drafts", "from-image"] and method == "POST":
            body = self._body()
            before = kb_auto.new_draft_ids()
            state = knowledge.extract_draft_from_image(
                str(body.get("image_data") or ""), str(body.get("filename") or ""),
                str(body.get("kind") or "参考图"), str(body.get("notes") or ""),
                str(body.get("folder_id") or ""))
            if body.get("drafts_only"):
                return self._json({"ok": True, "auto_added": [], "auto_kept": 0, **state})
            return self._json({"ok": True, **kb_auto.auto_intake(state, before)})
        if parts == ["kb", "drafts", "confirm-batch"] and method == "POST":
            body = self._body()
            return self._json({"ok": True, **kb_batch.confirm_batch(
                body.get("ids") or [], str(body.get("folder_id") or ""))})
        if parts == ["kb", "drafts", "discard-batch"] and method == "POST":
            return self._json({"ok": True, **kb_batch.discard_batch(self._body().get("ids") or [])})
        if len(parts) == 3 and parts[:2] == ["kb", "drafts"]:
            if method == "POST":
                return self._json({"ok": True, **knowledge.update_draft(parts[2], self._body())})
            if method == "DELETE":
                return self._json({"ok": True, **knowledge.discard_draft(parts[2])})
        if len(parts) == 4 and parts[0] == "kb" and parts[1] == "drafts" and parts[3] == "confirm" and method == "POST":
            return self._json({"ok": True, **knowledge.confirm_draft(parts[2], self._body())})

        if parts == ["skill-factory"] and method == "GET":
            return self._json({"ok": True, **skillfactory.get_state()})
        if parts == ["skill-factory", "generate"] and method == "POST":
            return self._json({"ok": True, **skillfactory.generate_draft(str(self._body().get("idea") or ""))})
        if len(parts) == 3 and parts[:2] == ["skill-factory", "drafts"]:
            if method == "POST":
                return self._json({"ok": True, **skillfactory.update_draft(parts[2], self._body())})
            if method == "DELETE":
                return self._json({"ok": True, **skillfactory.discard_draft(parts[2])})
        if len(parts) == 4 and parts[0] == "skill-factory" and parts[1] == "drafts" and parts[3] == "confirm" and method == "POST":
            return self._json({"ok": True, **skillfactory.confirm_draft(parts[2], self._body())})
        if len(parts) == 3 and parts[:2] == ["skill-factory", "custom"] and method == "DELETE":
            return self._json({"ok": True, **skillfactory.delete_custom(parts[2])})

        if parts == ["models"]:
            if method == "GET":
                return self._json({"ok": True, "models": models.list_models()})
            if method == "POST":
                return self._json({"ok": True, "model": models.add_model(self._body())})
        if len(parts) == 2 and parts[0] == "models" and method == "DELETE":
            ok = models.delete_model(parts[1])
            return self._json({"ok": True, "deleted": ok})
        if len(parts) == 3 and parts[0] == "models" and method == "POST":
            mid, action = parts[1], parts[2]
            if action == "test":
                return self._json({"ok": True, "result": models.test_model_by_id(mid)})
            if action == "default":
                return self._json({"ok": True, "model": models.set_default_model(mid)})
        return self._err("接口不存在", 404)

    # ---------- 静态与项目文件 ----------
    def _serve_static(self, name: str):
        target = (WEB_DIR / name).resolve()
        if target.parent != WEB_DIR.resolve() or not target.exists():
            return self._err("页面文件不存在", 404)
        ctype = STATIC_CTYPES.get(target.suffix.lower()) or mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        return self._send(200, target.read_bytes(), ctype)

    def _serve_project_file(self, project_id: str, rel_parts: list[str]):
        root = projects.project_root(project_id)
        target = (root.joinpath(*rel_parts)).resolve()
        try:
            target.relative_to(root.resolve())
        except ValueError:
            return self._err("文件路径不合法", 403)
        if not target.exists() or not target.is_file():
            return self._err("文件不存在", 404)
        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json", "image/svg+xml"):
            ctype += "; charset=utf-8"
        size = target.stat().st_size
        start, end = 0, size - 1
        status = 200
        rng = self.headers.get("Range")
        extra = {"Accept-Ranges": "bytes"}
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)", rng.strip())
            if m:
                if m.group(1):
                    start = int(m.group(1))
                if m.group(2):
                    end = min(int(m.group(2)), size - 1)
                elif not m.group(1):
                    start = 0
                if start > end or start >= size:
                    return self._send(416, b"", "text/plain", {"Content-Range": f"bytes */{size}"})
                status = 206
                extra["Content-Range"] = f"bytes {start}-{end}/{size}"
        with target.open("rb") as f:
            if status == 206:
                f.seek(start)
                data = f.read(end - start + 1)
            else:
                data = f.read()
        return self._send(status, data, ctype, extra)


def create_server(host: str = HOST, port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer((host, port), StudioHandler)
    if server.daemon_threads is None:
        server.daemon_threads = True
    return server


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    port = DEFAULT_PORT
    open_browser = "--no-browser" not in args
    for i, a in enumerate(args):
        if a == "--port" and i + 1 < len(args):
            try:
                port = int(args[i + 1])
            except ValueError:
                pass
    if not (WORKSPACE_ROOT / "projects").exists():
        PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    server = None
    for candidate in range(port, port + 20):
        try:
            server = create_server(HOST, candidate)
            port = candidate
            break
        except OSError:
            continue
    if server is None:
        print("端口被占用，启动失败。可用 --port 指定其他端口。")
        return 1
    url = f"http://{HOST}:{port}/"
    print(f"KbitAI Studio 已启动：{url}")
    print("说明：应用是 AI 辅助助手，所有关键结论均为“AI 建议”，需您确认后生效。")
    print("按 Ctrl+C 停止服务。")
    if open_browser:
        threading.Thread(target=lambda: webbrowser.open(url), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        server.server_close()
    return 0
