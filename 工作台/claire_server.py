#!/usr/bin/env python3
"""Claire workbench: UI, board, inbox, and shadow-clone worker."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
WORKBENCH = ROOT / "工作台"
BOARD = ROOT / "agent" / "项目看板.json"
INBOX = ROOT / "agent" / "收件箱.json"
THREADS = ROOT / "agent" / "项目对话"
TASK_FILE = ROOT / "agent" / "影分身_当前任务.md"
STATUS_FILE = ROOT / "agent" / "影分身状态.json"
SESSIONS = Path.home() / ".grok" / "agent-host-daemon" / "sessions"
PORT = 8765
AGENT_TIMEOUT_SEC = 60 * 45
# Same model as the Claire desktop chat: Grok 4.7, 256K, high, not fast.
CHAT_MODEL = "grok-4.7-high"

_lock = threading.Lock()
_board_lock = threading.Lock()
_wake = threading.Event()
_running: dict[str, dict] = {}
MAX_PARALLEL = 3


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _live_chat_title(session_id: str) -> str | None:
    if not session_id:
        return None
    meta = SESSIONS / session_id / "meta.json"
    if not meta.is_file():
        return None
    try:
        data = json.loads(meta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    title = (data.get("title") or "").strip()
    return title or None


def _board_with_live_titles() -> dict:
    board = _read_json(BOARD)
    for project in board.get("projects") or []:
        live = _live_chat_title(project.get("session_id") or "")
        if live:
            project["chat_title"] = live
    return board


def _thread_path(project_id: str) -> Path:
    safe = (project_id or "unknown").replace("\\", "_").replace("/", "_").replace("..", "_")
    return THREADS / f"{safe}.json"


def _migrate_legacy_threads() -> None:
    legacy = THREADS / "_.json"
    if not legacy.is_file():
        return
    data = _read_json(legacy)
    pid = (data.get("project_id") or "").strip()
    if not pid:
        return
    target = _thread_path(pid)
    if not target.is_file():
        target.write_text(legacy.read_text(encoding="utf-8"), encoding="utf-8")


def _read_thread(project_id: str) -> dict:
    data = _read_json(_thread_path(project_id))
    if "messages" not in data:
        data = {"project_id": project_id, "messages": []}
    return data


IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def _image_stamp(project: dict) -> dict[str, float]:
    folder = ROOT / str(project.get("folder") or "")
    stamps: dict[str, float] = {}
    if not folder.is_dir():
        return stamps
    for path in folder.rglob("*"):
        if path.is_file() and path.suffix.lower() in IMAGE_EXT:
            stamps[path.relative_to(ROOT).as_posix()] = path.stat().st_mtime
    return stamps


def _changed_images(before: dict[str, float], after: dict[str, float]) -> list[str]:
    changed = []
    for rel, mtime in after.items():
        if rel not in before or mtime > before[rel] + 0.01:
            changed.append(rel)
    return sorted(changed)


def _remember_previews(project_id: str, images: list[str]) -> None:
    if not images:
        return
    with _board_lock:
        board = _read_json(BOARD)
        for row in board.get("projects") or []:
            if row.get("id") != project_id:
                continue
            step = row.get("step") or "S1"
            previews = row.setdefault("previews", {})
            previews[step] = images
            break
        board["updated"] = _now()[:10]
        _write_json(BOARD, board)


def _project_bundle(project_id: str) -> dict:
    board = _board_with_live_titles()
    project = next((p for p in board.get("projects") or [] if p.get("id") == project_id), None)
    return {
        "project": project,
        "thread": _read_thread(project_id),
        "media": _project_media(project_id),
    }


def _project_media(project_id: str) -> dict:
    board = _read_json(BOARD)
    project = next((p for p in board.get("projects") or [] if p.get("id") == project_id), None)
    if not project:
        return {"images": [], "current": [], "step": ""}
    folder = ROOT / str(project.get("folder") or "")
    images: list[str] = []
    image_ext = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
    if folder.is_dir():
        for path in sorted(folder.rglob("*")):
            if path.is_file() and path.suffix.lower() in image_ext:
                images.append(path.relative_to(ROOT).as_posix())
    current: list[str] = []
    step = project.get("step") or ""
    for rel in (project.get("previews") or {}).get(step) or []:
        if Path(rel).suffix.lower() in image_ext:
            current.append(rel.replace("\\", "/"))
    if not current:
        current = images[:12]
    return {"images": images, "current": current, "step": step}


def _append_thread(project_id: str, role: str, text: str, extra: dict | None = None) -> None:
    thread = _read_thread(project_id)
    msg = {"role": role, "text": text, "at": _now()}
    if extra:
        msg.update(extra)
    thread["messages"].append(msg)
    thread["updated"] = msg["at"]
    _write_json(_thread_path(project_id), thread)


def _strip_ansi(text: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", text or "").strip()


def _publish_status() -> None:
    running = list(_running.values())
    inbox = _read_json(INBOX)
    queued = [
        {"project_id": x.get("project_id"), "project_name": x.get("project_name"), "inbox_id": x.get("id")}
        for x in inbox.get("items") or []
        if x.get("status") == "pending"
    ]
    _write_json(
        STATUS_FILE,
        {
            "state": "running" if running else "idle",
            "running": running,
            "queued": queued,
            "updated": _now(),
        },
    )


def _agent_bin() -> str:
    found = shutil.which("agent")
    if found:
        return found
    fallback = Path.home() / "AppData" / "Local" / "cursor-agent" / "agent.ps1"
    if fallback.is_file():
        return str(fallback)
    raise FileNotFoundError("找不到 agent 命令")


def _run_agent(args: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    bin_path = _agent_bin()
    if bin_path.lower().endswith(".ps1"):
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", bin_path, *args]
    else:
        cmd = [bin_path, *args]
    env = os.environ.copy()
    for key in ("CURSOR_API_KEY", "GROK_BUILD_API_KEY", "CURSOR_API_KEY_FILE"):
        env.pop(key, None)
    return subprocess.run(
        cmd,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
    )


def _create_chat() -> str:
    result = _run_agent(["create-chat"], timeout=60)
    chat_id = (result.stdout or "").strip().splitlines()
    chat_id = chat_id[-1].strip() if chat_id else ""
    if result.returncode != 0 or not re.fullmatch(r"[0-9a-fA-F-]{36}", chat_id):
        raise RuntimeError((result.stderr or result.stdout or "create-chat failed").strip())
    return chat_id


def _slug(name: str) -> str:
    raw = re.sub(r"\s+", "", name.strip()) or "project"
    raw = re.sub(r"[^\w\u4e00-\u9fff\-]+", "", raw)
    return raw[:40] or "project"


def _ensure_project(item: dict) -> dict:
    with _board_lock:
        return _ensure_project_unlocked(item)


def _ensure_project_unlocked(item: dict) -> dict:
    board = _read_json(BOARD)
    projects = board.setdefault("projects", [])
    pid = (item.get("project_id") or "").strip()
    name = (item.get("project_name") or "").strip()
    if pid and pid != "new":
        for project in projects:
            if project.get("id") == pid:
                return project
    for project in projects:
        if name and project.get("name") == name:
            return project

    folder_name = name or "新项目"
    folder = ROOT / "项目" / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "参考照片").mkdir(exist_ok=True)
    (folder / "打印文件").mkdir(exist_ok=True)
    confirm = folder / "确认记录.md"
    if not confirm.is_file():
        confirm.write_text(f"# {folder_name}\n\n由工作台新建。\n", encoding="utf-8")

    new_id = _slug(folder_name).lower()
    if any(p.get("id") == new_id for p in projects):
        new_id = f"{new_id}_{uuid.uuid4().hex[:4]}"
    clone_id = _create_chat()
    project = {
        "id": new_id,
        "name": folder_name,
        "folder": f"项目/{folder_name}",
        "priority": len(projects) + 1,
        "step": "S1",
        "step_label": "收输入",
        "status": "工作台新建，等影分身收输入",
        "waiting_on": "agent",
        "user_next": "看影分身回复，补图或尺寸",
        "agent_next": "读输入，缺什么列清单",
        "clone_session_id": clone_id,
        "previews": {},
    }
    projects.append(project)
    board["updated"] = _now()[:10]
    _write_json(BOARD, board)
    item["project_id"] = new_id
    item["project_name"] = folder_name
    _mark_inbox(item.get("id") or "", project_id=new_id, project_name=folder_name)
    return project


def _ensure_clone_session(project: dict) -> str:
    clone_id = (project.get("clone_session_id") or "").strip()
    if clone_id:
        return clone_id
    clone_id = _create_chat()
    with _board_lock:
        board = _read_json(BOARD)
        for row in board.get("projects") or []:
            if row.get("id") == project.get("id"):
                row["clone_session_id"] = clone_id
                project["clone_session_id"] = clone_id
                break
        board["updated"] = _now()[:10]
        _write_json(BOARD, board)
    return clone_id


def _task_file(project_id: str) -> Path:
    safe = (project_id or "unknown").replace("\\", "_").replace("/", "_").replace("..", "_")
    return ROOT / "agent" / f"影分身_{safe}.md"


def _build_prompt(project: dict, item: dict) -> str:
    task_path = _task_file(project.get("id") or "unknown")
    task_path.write_text(
        "\n".join(
            [
                f"# 工作台反馈 · {project.get('name')}",
                "",
                f"- 项目 id: {project.get('id')}",
                f"- 文件夹: {project.get('folder')}",
                f"- 当前步: {project.get('step')} {project.get('step_label') or ''}",
                f"- 收件编号: {item.get('id')}",
                "",
                "## 用户原文",
                "",
                item.get("message") or "",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return (
        "你是 Claire 的影分身，只处理工作台交来的这一个项目。\n"
        f"项目名：{project.get('name')}\n"
        f"文件夹：{ROOT / project.get('folder', '')}\n"
        f"用户反馈全文在：{task_path}\n"
        "先读 AGENT.md、agent/工作流程.md、agent/流程闸门.md，以及该项目的确认记录、尺寸、参考照片。\n"
        "按用户这句话推进。用户说可以 / 没问题 / 用这个版本 / 出文件，就进入下一步，不要再讲流程。\n"
        "做完后更新该项目确认记录。更新 agent/项目看板.json 时只改本项目这一条，先读再写，不要覆盖其他项目。\n"
        "本轮新出的图放到该项目 参考照片/。\n"
        "最后用中文直接回复用户，结论先行。回复会出现在工作台这个项目页里。\n"
        "不要让用户再去别的对话里复制粘贴。"
    )


def _mark_inbox(item_id: str, **fields) -> None:
    if not item_id:
        return
    with _lock:
        inbox = _read_json(INBOX)
        for row in inbox.get("items") or []:
            if row.get("id") == item_id:
                row.update(fields)
                break
        inbox["updated"] = _now()[:10]
        _write_json(INBOX, inbox)


def _process_one(item: dict) -> None:
    item_id = item["id"]
    _mark_inbox(item_id, status="running", started_at=_now())
    project = _ensure_project(item)
    project_id = project["id"]
    _append_thread(project_id, "user", item.get("message") or "", {"inbox_id": item_id})
    claim_key = (item.get("project_id") or "").strip()
    if not claim_key or claim_key == "new":
        claim_key = f"new:{(item.get('project_name') or item_id)}"
    _running.pop(claim_key, None)
    _running[project_id] = {
        "project_id": project_id,
        "project_name": project.get("name"),
        "inbox_id": item_id,
    }
    _publish_status()
    try:
        before = _image_stamp(project)
        clone_id = _ensure_clone_session(project)
        prompt = _build_prompt(project, item)
        result = _run_agent(
            [
                "-p",
                "--trust",
                "--force",
                "--workspace",
                str(ROOT),
                "--resume",
                clone_id,
                "--model",
                CHAT_MODEL,
                "--output-format",
                "text",
                prompt,
            ],
            timeout=AGENT_TIMEOUT_SEC,
        )
        reply = _strip_ansi(result.stdout or "")
        if result.returncode != 0:
            err = _strip_ansi(result.stderr or reply or f"exit {result.returncode}")
            _append_thread(project_id, "assistant", "影分身这次没做成：\n" + err, {"inbox_id": item_id, "ok": False})
            _mark_inbox(item_id, status="error", error=err, finished_at=_now())
        else:
            if not reply:
                reply = "做完了，但没有返回文字。请看项目文件夹和看板是否已更新。"
            fresh = _read_json(BOARD)
            latest = next((p for p in fresh.get("projects") or [] if p.get("id") == project_id), project)
            images = _changed_images(before, _image_stamp(latest))
            if images:
                _remember_previews(project_id, images)
            _append_thread(project_id, "assistant", reply, {"inbox_id": item_id, "ok": True, "images": images})
            _mark_inbox(item_id, status="done", finished_at=_now(), reply=reply[:2000], images=images)
    except Exception as exc:  # noqa: BLE001
        _append_thread(project_id, "assistant", "影分身这次没做成：\n" + str(exc), {"inbox_id": item_id, "ok": False})
        _mark_inbox(item_id, status="error", error=str(exc), finished_at=_now())
    finally:
        _running.pop(project_id, None)
        _publish_status()
        _wake.set()


def _claim_next() -> dict | None:
    with _lock:
        if len(_running) >= MAX_PARALLEL:
            return None
        inbox = _read_json(INBOX)
        busy_names = {v.get("project_name") for v in _running.values()}
        busy_ids = set(_running)
        for item in inbox.get("items") or []:
            if item.get("status") != "pending":
                continue
            pid = (item.get("project_id") or "").strip()
            name = (item.get("project_name") or "").strip()
            if pid and pid != "new" and pid in busy_ids:
                continue
            if name and name in busy_names:
                continue
            item["status"] = "running"
            item["started_at"] = _now()
            inbox["updated"] = _now()[:10]
            _write_json(INBOX, inbox)
            claim_key = pid if pid and pid != "new" else f"new:{name or item.get('id')}"
            _running[claim_key] = {
                "project_id": pid,
                "project_name": name,
                "inbox_id": item.get("id"),
            }
            return dict(item)
    return None


def _worker_loop() -> None:
    _publish_status()
    while True:
        _wake.wait(timeout=2)
        _wake.clear()
        while True:
            item = _claim_next()
            if not item:
                break
            threading.Thread(target=_process_one, args=(item,), daemon=True).start()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WORKBENCH), **kwargs)

    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/board":
            self._json_response(_board_with_live_titles())
            return
        if parsed.path == "/api/inbox":
            self._json_response(_read_json(INBOX))
            return
        if parsed.path == "/api/worker":
            self._json_response(_read_json(STATUS_FILE) or {"state": "idle", "running": [], "queued": []})
            return
        if parsed.path == "/api/thread":
            qs = parse_qs(parsed.query)
            pid = (qs.get("project_id") or [""])[0]
            self._json_response(_read_thread(pid))
            return
        if parsed.path == "/api/media":
            qs = parse_qs(parsed.query)
            pid = (qs.get("project_id") or [""])[0]
            self._json_response(_project_media(pid))
            return
        if parsed.path == "/api/project":
            qs = parse_qs(parsed.query)
            pid = (qs.get("project_id") or [""])[0]
            self._json_response(_project_bundle(pid))
            return
        if parsed.path == "/api/file":
            qs = parse_qs(parsed.query)
            rel = (qs.get("path") or [""])[0]
            self._serve_claire_file(rel)
            return
        if parsed.path in ("/", "/index.html"):
            self.path = "/Claire打印工作台.html"
        super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8") if length else "{}"
        try:
            payload = json.loads(body) if body.strip() else {}
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
            return

        if parsed.path == "/api/inbox":
            self._append_inbox(payload)
            return
        if parsed.path == "/api/voice-clean":
            self._clean_voice(payload)
            return
        self.send_error(404)

    def _json_response(self, data: dict, status: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _clean_voice(self, payload: dict) -> None:
        text = (payload.get("text") or "").strip()
        if not text:
            self.send_error(400, "text required")
            return
        raw_path = ROOT / "agent" / "语音原文.txt"
        raw_path.write_text(text + "\n", encoding="utf-8")
        prompt = (
            "请读取文件 "
            + str(raw_path)
            + " 里的语音识别原文，整理成清楚的中文。"
            "保留原意、尺寸和数字，补上标点，改正明显听错的词，把口语长句理顺。"
            "不要扩写，不要回答里面的问题，不要解释。只输出整理后的正文。"
        )
        try:
            result = _run_agent(
                [
                    "-p",
                    "--mode",
                    "ask",
                    "--trust",
                    "--model",
                    CHAT_MODEL,
                    "--output-format",
                    "text",
                    prompt,
                ],
                timeout=180,
            )
            cleaned = _strip_ansi(result.stdout or "")
            if result.returncode != 0 or not cleaned:
                self._json_response({"ok": False, "text": text, "error": _strip_ansi(result.stderr or "整理失败")})
                return
            self._json_response({"ok": True, "text": cleaned})
        except Exception as exc:  # noqa: BLE001
            self._json_response({"ok": False, "text": text, "error": str(exc)})

    def _append_inbox(self, payload: dict) -> None:
        project_id = (payload.get("project_id") or "").strip()
        project_name = (payload.get("project_name") or "").strip()
        chat_title = (payload.get("chat_title") or "").strip()
        session_id = (payload.get("session_id") or "").strip()
        message = (payload.get("message") or "").strip()
        if not message:
            self.send_error(400, "message required")
            return
        with _lock:
            inbox = _read_json(INBOX)
            if "items" not in inbox:
                inbox["items"] = []
            item = {
                "id": str(uuid.uuid4())[:8],
                "created_at": _now(),
                "status": "pending",
                "project_id": project_id,
                "project_name": project_name,
                "chat_title": chat_title,
                "session_id": session_id,
                "message": message,
            }
            inbox["items"].append(item)
            inbox["updated"] = _now()[:10]
            _write_json(INBOX, inbox)
        _wake.set()
        self._json_response({"ok": True, "item": item})

    def _serve_claire_file(self, rel: str) -> None:
        rel = rel.replace("\\", "/").lstrip("/")
        if ".." in rel.split("/"):
            self.send_error(403)
            return
        target = (ROOT / rel).resolve()
        try:
            target.relative_to(ROOT.resolve())
        except ValueError:
            self.send_error(403)
            return
        if not target.is_file():
            self.send_error(404)
            return
        suffix = target.suffix.lower()
        ctype = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
            ".gif": "image/gif",
            ".md": "text/markdown; charset=utf-8",
            ".txt": "text/plain; charset=utf-8",
        }.get(suffix, "application/octet-stream")
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    THREADS.mkdir(parents=True, exist_ok=True)
    _migrate_legacy_threads()
    worker = threading.Thread(target=_worker_loop, name="claire-clone", daemon=True)
    worker.start()
    _wake.set()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Claire workbench: http://127.0.0.1:{PORT}/")
    print(f"Root: {ROOT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
