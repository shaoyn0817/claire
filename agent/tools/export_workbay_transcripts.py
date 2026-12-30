#!/usr/bin/env python3
"""Export local Cursor agent transcripts into agent/对话归档/ for portability."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "agent" / "工作舱索引.json"
PROJECTS_TRANSCRIPTS = (
    Path.home() / ".grok" / "agent-host-daemon" / "projects" / "C-Users-NINGMEI-Desktop-Claire" / "agent-transcripts"
)
OUT = ROOT / "agent" / "对话归档"
MAX_ASSISTANT_CHARS = 12000
MAX_USER_CHARS = 4000


def find_jsonl(session_id: str) -> Path | None:
    if not session_id:
        return None
    direct = PROJECTS_TRANSCRIPTS / session_id / f"{session_id}.jsonl"
    if direct.is_file():
        return direct
    return None


def iter_messages(jsonl_path: Path):
    with jsonl_path.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("type") not in (None, "message"):
                continue
            role = row.get("role")
            if role not in ("user", "assistant"):
                # nested in message object
                msg = row.get("message") or row
                if isinstance(msg, dict):
                    role = msg.get("role") or role
            text = ""
            if isinstance(row.get("text"), str):
                text = row["text"]
            elif isinstance(row.get("content"), str):
                text = row["content"]
            elif isinstance(row.get("message"), dict):
                m = row["message"]
                if isinstance(m.get("content"), list):
                    for part in m["content"]:
                        if isinstance(part, dict) and part.get("type") == "text":
                            text += part.get("text", "")
                elif isinstance(m.get("content"), str):
                    text = m["content"]
            text = re.sub(r"\s+\n", "\n", (text or "").strip())
            if text and role in ("user", "assistant"):
                yield role, text


def export_session(session_id: str, title: str, out_path: Path) -> str:
    jsonl = find_jsonl(session_id)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if not jsonl:
        out_path.write_text(
            f"# {title}\n\nsession: `{session_id}`\n\n本机未找到对话 jsonl（可能只在云端）。**以各项目 `确认记录.md` 与工作台 thread 为准。**\n",
            encoding="utf-8",
        )
        return "missing"
    lines = [f"# {title}", "", f"session: `{session_id}`", f"source: `{jsonl}`", ""]
    n = 0
    for role, text in iter_messages(jsonl):
        cap = MAX_USER_CHARS if role == "user" else MAX_ASSISTANT_CHARS
        if len(text) > cap:
            text = text[:cap] + "\n\n…（截断，完整对话以本机 Cursor 或 compaction 为准）"
        lines.append(f"## {'用户' if role == 'user' else '助手'}")
        lines.append("")
        lines.append(text)
        lines.append("")
        n += 1
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return f"{n} msgs"


def main() -> None:
    data = json.loads(INDEX.read_text(encoding="utf-8"))
    stats: list[str] = []
    for proj in data.get("projects") or []:
        pid = proj["id"]
        for kind, key in [("main_bay", "主舱"), ("shadow_bay", "影分身")]:
            bay = proj.get(kind)
            if not bay:
                continue
            sid = bay.get("session_id", "")
            arc = bay.get("archive") or f"agent/对话归档/{pid}/{key}.md"
            title = f"{proj['name']} · {key} · {bay.get('chat_title') or sid[:8]}"
            if kind == "shadow_bay":
                title = f"{proj['name']} · 影分身 · {sid[:8]}"
            rel = arc.replace("主舱_", "").replace("影分身.md", "影分身.md")
            out = ROOT / arc
            stats.append(f"{arc}: {export_session(sid, title, out)}")
    for plat in data.get("platform_bays") or []:
        out = ROOT / plat["archive"]
        out.parent.mkdir(parents=True, exist_ok=True)
        parts = [f"# {plat['name']}", ""]
        for sid in plat.get("session_ids") or []:
            jsonl = find_jsonl(sid)
            parts.append(f"## session `{sid}`")
            parts.append("")
            if not jsonl:
                parts.append("（本机无 jsonl）")
                parts.append("")
                continue
            for role, text in iter_messages(jsonl):
                cap = MAX_USER_CHARS if role == "user" else 8000
                if len(text) > cap:
                    text = text[:cap] + "\n…"
                parts.append(f"### {'用户' if role == 'user' else '助手'}")
                parts.append("")
                parts.append(text)
                parts.append("")
        out.write_text("\n".join(parts), encoding="utf-8")
        stats.append(f"{plat['archive']}: platform")
    print("\n".join(stats))


if __name__ == "__main__":
    main()