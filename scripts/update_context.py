#!/usr/bin/env python3
"""Deterministic context file helper for the context-manager skill."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

LOG_DIR = "ailog"
CONTEXT_FILE = "project_context.yaml"
ARCHIVE_FILE = "project_context.archive.yaml"
DEFAULT_MODEL = "unknown"
DEFAULT_PLATFORM = "unknown"
KNOWN_STATUSES = {"not_started", "in_progress", "blocked", "completed", "unknown"}


class ParseError(ValueError):
    """Raised when the lightweight YAML parser cannot understand the file."""


def now_timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def ensure_string(value: Any, default: str = "") -> str:
    if value is None:
        return default
    text = str(value)
    return text if text else default


def unique_strings(values: list[Any]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        text = ensure_string(value).strip()
        if not text or text in seen:
            continue
        seen.add(text)
        result.append(text)
    return result


def parse_inline_list(text: str) -> list[Any]:
    if text == "[]":
        return []
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return parsed
    except json.JSONDecodeError:
        pass

    inner = text[1:-1].strip()
    if not inner:
        return []

    items: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    escape = False
    for ch in inner:
        if escape:
            buf.append(ch)
            escape = False
            continue
        if ch == "\\" and quote == '"':
            buf.append(ch)
            escape = True
            continue
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in {'"', "'"}:
            buf.append(ch)
            quote = ch
            continue
        if ch == ",":
            items.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    items.append("".join(buf).strip())
    return [parse_scalar(item) for item in items if item]


def parse_scalar(text: str) -> Any:
    text = text.strip()
    if text == "[]":
        return []
    if text == "{}":
        return {}
    if text.startswith("[") and text.endswith("]"):
        return parse_inline_list(text)
    if text.startswith('"') and text.endswith('"'):
        return json.loads(text)
    if text.startswith("'") and text.endswith("'"):
        return text[1:-1].replace("''", "'")
    lowered = text.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if lowered in {"null", "none", "~"}:
        return None
    return text


def is_mapping_item(text: str) -> bool:
    return bool(re.match(r"^[A-Za-z0-9_-]+\s*:", text))


def preprocess_yaml(text: str) -> list[tuple[int, str]]:
    lines: list[tuple[int, str]] = []
    for raw in text.splitlines():
        if not raw.strip():
            continue
        stripped = raw.lstrip(" ")
        if stripped.startswith("#"):
            continue
        indent = len(raw) - len(stripped)
        if "\t" in raw[:indent]:
            raise ParseError("Tabs are not supported in context YAML indentation.")
        lines.append((indent, stripped))
    return lines


def parse_yaml(text: str) -> Any:
    lines = preprocess_yaml(text)
    if not lines:
        return {}
    value, index = parse_block(lines, 0, lines[0][0])
    if index != len(lines):
        raise ParseError("Unexpected trailing YAML content.")
    return value


def parse_block(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[Any, int]:
    if index >= len(lines):
        return {}, index
    _, text = lines[index]
    if text.startswith("-"):
        return parse_list(lines, index, indent)
    return parse_dict(lines, index, indent)


def parse_dict(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[dict[str, Any], int]:
    data: dict[str, Any] = {}
    while index < len(lines):
        current_indent, text = lines[index]
        if current_indent < indent:
            break
        if current_indent != indent:
            raise ParseError(f"Unexpected indentation near: {text}")
        if text.startswith("-"):
            break
        if ":" not in text:
            raise ParseError(f"Expected key/value pair, got: {text}")
        key, rest = text.split(":", 1)
        key = key.strip()
        rest = rest.strip()
        index += 1
        if rest:
            value = parse_scalar(rest)
        elif index < len(lines) and lines[index][0] > current_indent:
            value, index = parse_block(lines, index, current_indent + 2)
        else:
            value = {}
        data[key] = value
    return data, index


def parse_list(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[list[Any], int]:
    items: list[Any] = []
    while index < len(lines):
        current_indent, text = lines[index]
        if current_indent < indent:
            break
        if current_indent != indent or not text.startswith("-"):
            break
        rest = text[1:].strip()
        index += 1

        if not rest:
            if index < len(lines) and lines[index][0] > current_indent:
                item, index = parse_block(lines, index, current_indent + 2)
            else:
                item = None
        elif is_mapping_item(rest):
            key, value_text = rest.split(":", 1)
            key = key.strip()
            value_text = value_text.strip()
            item = {}
            if value_text:
                item[key] = parse_scalar(value_text)
            elif index < len(lines) and lines[index][0] > current_indent:
                value, index = parse_block(lines, index, current_indent + 2)
                item[key] = value
            else:
                item[key] = {}
            if index < len(lines) and lines[index][0] > current_indent:
                extra, index = parse_dict(lines, index, current_indent + 2)
                item.update(extra)
        else:
            item = parse_scalar(rest)
        items.append(item)
    return items, index


def quote_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def dump_yaml(value: Any, indent: int = 0) -> str:
    if isinstance(value, dict):
        lines: list[str] = []
        for key, item in value.items():
            prefix = " " * indent + f"{key}:"
            if isinstance(item, dict):
                if item:
                    lines.append(prefix)
                    lines.append(dump_yaml(item, indent + 2))
                else:
                    lines.append(prefix + " {}")
            elif isinstance(item, list):
                if item:
                    lines.append(prefix)
                    lines.append(dump_yaml(item, indent + 2))
                else:
                    lines.append(prefix + " []")
            else:
                lines.append(prefix + " " + dump_scalar(item))
        return "\n".join(lines)
    if isinstance(value, list):
        lines = []
        for item in value:
            prefix = " " * indent + "-"
            if isinstance(item, dict):
                if item:
                    lines.append(prefix)
                    lines.append(dump_yaml(item, indent + 2))
                else:
                    lines.append(prefix + " {}")
            elif isinstance(item, list):
                if item:
                    lines.append(prefix)
                    lines.append(dump_yaml(item, indent + 2))
                else:
                    lines.append(prefix + " []")
            else:
                lines.append(prefix + " " + dump_scalar(item))
        return "\n".join(lines)
    return " " * indent + dump_scalar(value)


def dump_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return quote_string(ensure_string(value))


def add_extras(result: dict[str, Any], original: Any, known_keys: list[str]) -> dict[str, Any]:
    if isinstance(original, dict):
        for key, value in original.items():
            if key not in known_keys:
                result[key] = value
    return result


def normalize_source(data: Any) -> dict[str, Any]:
    original = data if isinstance(data, dict) else {}
    result = {
        "model": ensure_string(original.get("model"), DEFAULT_MODEL),
        "platform": ensure_string(original.get("platform"), DEFAULT_PLATFORM),
    }
    return add_extras(result, original, ["model", "platform"])


def normalize_current_state(data: Any) -> dict[str, Any]:
    original = data if isinstance(data, dict) else {}
    status = ensure_string(original.get("status"), "unknown")
    if status not in KNOWN_STATUSES:
        status = "unknown"
    result = {
        "active_task": ensure_string(original.get("active_task")),
        "status": status,
        "summary": ensure_string(original.get("summary")),
        "next_steps": unique_strings(list(original.get("next_steps", []))) if isinstance(original.get("next_steps"), list) else [],
        "blockers": unique_strings(list(original.get("blockers", []))) if isinstance(original.get("blockers"), list) else [],
        "updated_at": ensure_string(original.get("updated_at")),
        "source": normalize_source(original.get("source")),
    }
    return add_extras(result, original, ["active_task", "status", "summary", "next_steps", "blockers", "updated_at", "source"])


def normalize_session(item: Any) -> dict[str, Any]:
    original = item if isinstance(item, dict) else {"summary": ensure_string(item)}
    status = ensure_string(original.get("status"), "unknown")
    if status not in KNOWN_STATUSES:
        status = "unknown"
    result = {
        "at": ensure_string(original.get("at")),
        "task": ensure_string(original.get("task")),
        "status": status,
        "summary": ensure_string(original.get("summary")),
        "outputs": unique_strings(list(original.get("outputs", []))) if isinstance(original.get("outputs"), list) else [],
        "changed_files": unique_strings(list(original.get("changed_files", []))) if isinstance(original.get("changed_files"), list) else [],
        "next_steps": unique_strings(list(original.get("next_steps", []))) if isinstance(original.get("next_steps"), list) else [],
        "source": normalize_source(original.get("source")),
    }
    return add_extras(result, original, ["at", "task", "status", "summary", "outputs", "changed_files", "next_steps", "source"])


def normalize_decision(item: Any) -> dict[str, Any]:
    original = item if isinstance(item, dict) else {"decision": ensure_string(item)}
    result = {
        "at": ensure_string(original.get("at")),
        "decision": ensure_string(original.get("decision")),
        "reason": ensure_string(original.get("reason")),
        "impact": ensure_string(original.get("impact")),
        "source": normalize_source(original.get("source")),
    }
    return add_extras(result, original, ["at", "decision", "reason", "impact", "source"])


def normalize_todo(item: Any) -> dict[str, Any]:
    original = item if isinstance(item, dict) else {"task": ensure_string(item)}
    priority = ensure_string(original.get("priority"), "medium").lower()
    if priority not in {"low", "medium", "high"}:
        priority = "medium"
    status = ensure_string(original.get("status"), "pending").lower()
    result = {
        "task": ensure_string(original.get("task")),
        "priority": priority,
        "status": status,
        "notes": ensure_string(original.get("notes")),
    }
    return add_extras(result, original, ["task", "priority", "status", "notes"])


def normalize_milestone(item: Any) -> dict[str, Any]:
    original = item if isinstance(item, dict) else {"summary": ensure_string(item)}
    result = {
        "at": ensure_string(original.get("at")),
        "event": ensure_string(original.get("event")),
        "summary": ensure_string(original.get("summary")),
    }
    return add_extras(result, original, ["at", "event", "summary"])


def normalize_context(data: Any) -> dict[str, Any]:
    original = data if isinstance(data, dict) else {}
    result = {
        "project": ensure_string(original.get("project")),
        "context": ensure_string(original.get("context")),
        "current_state": normalize_current_state(original.get("current_state")),
        "recent_sessions": [normalize_session(item) for item in list(original.get("recent_sessions", []))] if isinstance(original.get("recent_sessions"), list) else [],
        "decisions": [normalize_decision(item) for item in list(original.get("decisions", []))] if isinstance(original.get("decisions"), list) else [],
        "todo": [normalize_todo(item) for item in list(original.get("todo", []))] if isinstance(original.get("todo"), list) else [],
        "milestones": [normalize_milestone(item) for item in list(original.get("milestones", []))] if isinstance(original.get("milestones"), list) else [],
    }
    return add_extras(result, original, ["project", "context", "current_state", "recent_sessions", "decisions", "todo", "milestones"])


def normalize_archive(data: Any, project_name: str) -> dict[str, Any]:
    original = data if isinstance(data, dict) else {}
    archive_entries = list(original.get("archive", [])) if isinstance(original.get("archive"), list) else []
    normalized_entries = []
    for item in archive_entries:
        entry = item if isinstance(item, dict) else {"summary": ensure_string(item)}
        normalized_entries.append(
            add_extras(
                {
                    "period": ensure_string(entry.get("period")),
                    "summary": ensure_string(entry.get("summary")),
                    "sessions": [normalize_session(session) for session in list(entry.get("sessions", []))] if isinstance(entry.get("sessions"), list) else [],
                    "decisions": [normalize_decision(decision) for decision in list(entry.get("decisions", []))] if isinstance(entry.get("decisions"), list) else [],
                    "milestones": [normalize_milestone(milestone) for milestone in list(entry.get("milestones", []))] if isinstance(entry.get("milestones"), list) else [],
                },
                entry,
                ["period", "summary", "sessions", "decisions", "milestones"],
            )
        )
    result = {
        "project": ensure_string(original.get("project"), project_name),
        "archive": normalized_entries,
    }
    return add_extras(result, original, ["project", "archive"])


def load_context(path: Path) -> dict[str, Any]:
    if not path.exists():
        return normalize_context({})
    return normalize_context(parse_yaml(path.read_text(encoding="utf-8")))


def load_archive(path: Path, project_name: str) -> dict[str, Any]:
    if not path.exists():
        return normalize_archive({}, project_name)
    return normalize_archive(parse_yaml(path.read_text(encoding="utf-8")), project_name)


def write_yaml_file(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup = path.with_suffix(path.suffix + ".bak")
        shutil.copyfile(path, backup)
    text = dump_yaml(data).rstrip() + "\n"
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(text, encoding="utf-8")
    temp_path.replace(path)


def format_period(sessions: list[dict[str, Any]]) -> str:
    timestamps = [ensure_string(session.get("at")).strip() for session in sessions if ensure_string(session.get("at")).strip()]
    if not timestamps:
        return "unknown"
    first = timestamps[0]
    last = timestamps[-1]
    return first if first == last else f"{first} -> {last}"


def trim_archive_session(session: dict[str, Any]) -> dict[str, Any]:
    return {
        "at": ensure_string(session.get("at")),
        "task": ensure_string(session.get("task")),
        "summary": ensure_string(session.get("summary")),
        "outputs": unique_strings(list(session.get("outputs", []))) if isinstance(session.get("outputs"), list) else [],
        "source": normalize_source(session.get("source")),
    }


def merge_todo_items(existing: list[dict[str, Any]], new_tasks: list[str], priority: str) -> list[dict[str, Any]]:
    indexed = {item.get("task", ""): item for item in existing if item.get("task")}
    for task in new_tasks:
        indexed[task] = normalize_todo({"task": task, "priority": priority, "status": "pending", "notes": indexed.get(task, {}).get("notes", "")})
    return [indexed[key] for key in indexed]


def remove_done_todos(existing: list[dict[str, Any]], done_tasks: list[str]) -> list[dict[str, Any]]:
    done_set = set(done_tasks)
    return [item for item in existing if item.get("task") not in done_set]


def find_paths(root: Path) -> tuple[Path, Path]:
    log_dir = root / LOG_DIR
    return log_dir / CONTEXT_FILE, log_dir / ARCHIVE_FILE


def get_root(root_arg: str) -> Path:
    root = Path(root_arg).expanduser()
    if not root.is_absolute():
        root = Path.cwd() / root
    return root


def command_init(args: argparse.Namespace) -> int:
    root = get_root(args.root)
    context_path, _ = find_paths(root)
    data = load_context(context_path) if context_path.exists() else normalize_context({})
    if args.project:
        data["project"] = args.project
    if args.context:
        data["context"] = args.context
    if not data["current_state"]["updated_at"]:
        data["current_state"]["updated_at"] = args.at or now_timestamp()
    if args.model:
        data["current_state"]["source"]["model"] = args.model
    if args.platform:
        data["current_state"]["source"]["platform"] = args.platform
    write_yaml_file(context_path, data)
    print(f"Initialized {context_path}")
    return 0


def command_read(args: argparse.Namespace) -> int:
    root = get_root(args.root)
    context_path, archive_path = find_paths(root)
    if args.archive:
        if not archive_path.exists():
            print(f"No archive file found at {archive_path}")
            return 1
        archive = load_archive(archive_path, "")
        print(f"Project: {archive.get('project', '') or 'unknown'}")
        print(f"Archive entries: {len(archive.get('archive', []))}")
        for entry in archive.get("archive", [])[-args.limit :]:
            print(f"- {entry.get('period', 'unknown')}: {entry.get('summary', '')}")
        return 0

    if not context_path.exists():
        print(f"No context file found at {context_path}")
        return 1

    data = load_context(context_path)
    current = data["current_state"]
    print(f"Project: {data.get('project') or 'unknown'}")
    print(f"Active task: {current.get('active_task') or 'unknown'}")
    print(f"Status: {current.get('status') or 'unknown'}")
    print(f"Summary: {current.get('summary') or ''}")
    print(f"Updated at: {current.get('updated_at') or 'unknown'}")

    next_steps = current.get("next_steps", [])
    blockers = current.get("blockers", [])
    if next_steps:
        print("Next steps:")
        for item in next_steps:
            print(f"- {item}")
    if blockers:
        print("Blockers:")
        for item in blockers:
            print(f"- {item}")

    sessions = data.get("recent_sessions", [])[-args.limit :]
    if sessions:
        print("Recent sessions:")
        for session in sessions:
            print(
                f"- {session.get('at') or 'unknown'} | {session.get('task') or 'unknown'} | "
                f"{session.get('status') or 'unknown'} | {session.get('summary') or ''}"
            )

    todos = data.get("todo", [])
    if todos:
        print("Todo:")
        for item in todos:
            print(f"- [{item.get('priority', 'medium')}/{item.get('status', 'pending')}] {item.get('task', '')}")

    decisions = data.get("decisions", [])[-args.limit :]
    if decisions:
        print("Decisions:")
        for item in decisions:
            print(f"- {item.get('at') or 'unknown'} | {item.get('decision') or ''}")
    return 0


def command_update(args: argparse.Namespace) -> int:
    root = get_root(args.root)
    context_path, _ = find_paths(root)
    data = load_context(context_path)

    timestamp = args.at or now_timestamp()
    model = args.model or data["current_state"]["source"].get("model") or DEFAULT_MODEL
    platform = args.platform or data["current_state"]["source"].get("platform") or DEFAULT_PLATFORM

    if args.project:
        data["project"] = args.project
    if args.context:
        data["context"] = args.context

    current = data["current_state"]
    if args.task:
        current["active_task"] = args.task
    if args.status:
        current["status"] = args.status if args.status in KNOWN_STATUSES else "unknown"
    if args.summary:
        current["summary"] = args.summary
    if args.next_step is not None:
        current["next_steps"] = unique_strings(args.next_step)
    if args.blocker is not None:
        current["blockers"] = unique_strings(args.blocker)
    if args.clear_blockers:
        current["blockers"] = []
    current["updated_at"] = timestamp
    current["source"] = normalize_source({"model": model, "platform": platform})

    should_add_session = not args.no_session and any(
        [
            args.task,
            args.session_task,
            args.summary,
            args.session_summary,
            args.output,
            args.changed_file,
            args.next_step,
        ]
    )
    if should_add_session:
        session = normalize_session(
            {
                "at": timestamp,
                "task": args.session_task or args.task or current.get("active_task", ""),
                "status": args.session_status or args.status or current.get("status", "unknown"),
                "summary": args.session_summary or args.summary or current.get("summary", ""),
                "outputs": args.output or [],
                "changed_files": args.changed_file or [],
                "next_steps": args.next_step or [],
                "source": {"model": model, "platform": platform},
            }
        )
        data["recent_sessions"].append(session)

    if args.decision:
        data["decisions"].append(
            normalize_decision(
                {
                    "at": timestamp,
                    "decision": args.decision,
                    "reason": args.decision_reason or "",
                    "impact": args.decision_impact or "",
                    "source": {"model": model, "platform": platform},
                }
            )
        )

    todos = data["todo"]
    if args.done_todo:
        todos = remove_done_todos(todos, args.done_todo)
    if args.todo:
        todos = merge_todo_items(todos, unique_strings(args.todo), args.todo_priority)
    data["todo"] = todos

    if args.milestone:
        data["milestones"].append(
            normalize_milestone(
                {
                    "at": timestamp.split(" ")[0],
                    "event": args.milestone,
                    "summary": args.milestone_summary or args.summary or "",
                }
            )
        )

    data = normalize_context(data)
    write_yaml_file(context_path, data)
    print(f"Updated {context_path}")
    return 0


def command_archive(args: argparse.Namespace) -> int:
    root = get_root(args.root)
    context_path, archive_path = find_paths(root)
    if not context_path.exists():
        print(f"No context file found at {context_path}")
        return 1

    data = load_context(context_path)
    keep = max(args.keep, 0)
    sessions = data.get("recent_sessions", [])
    if len(sessions) <= keep:
        print("No archive action needed.")
        return 0

    moving = sessions[:-keep] if keep else sessions[:]
    data["recent_sessions"] = sessions[-keep:] if keep else []

    archive = load_archive(archive_path, data.get("project", ""))
    archive_entry = {
        "period": format_period(moving),
        "summary": f"Compacted {len(moving)} session(s) from active context.",
        "sessions": [trim_archive_session(item) for item in moving],
        "decisions": [],
        "milestones": [],
    }
    archive["archive"].append(archive_entry)

    write_yaml_file(context_path, normalize_context(data))
    write_yaml_file(archive_path, normalize_archive(archive, data.get("project", "")))
    print(f"Archived {len(moving)} session(s) into {archive_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Context manager helper script.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Initialize project_context.yaml")
    init_parser.add_argument("--root", default=".", help="Project root. Context files are stored in its ailog/ directory.")
    init_parser.add_argument("--project", default="", help="Project name.")
    init_parser.add_argument("--context", default="", help="Project background/context.")
    init_parser.add_argument("--model", default="", help="Source model name.")
    init_parser.add_argument("--platform", default="", help="Source platform/tool.")
    init_parser.add_argument("--at", default="", help="Explicit timestamp.")
    init_parser.set_defaults(func=command_init)

    read_parser = subparsers.add_parser("read", help="Read current context or archive")
    read_parser.add_argument("--root", default=".", help="Project root. Context files are stored in its ailog/ directory.")
    read_parser.add_argument("--archive", action="store_true", help="Read the archive file instead of the primary file.")
    read_parser.add_argument("--limit", type=int, default=3, help="How many recent items to show.")
    read_parser.set_defaults(func=command_read)

    update_parser = subparsers.add_parser("update", help="Update project context")
    update_parser.add_argument("--root", default=".", help="Project root. Context files are stored in its ailog/ directory.")
    update_parser.add_argument("--project", default="", help="Project name.")
    update_parser.add_argument("--context", default="", help="Project background/context.")
    update_parser.add_argument("--task", default="", help="Current active task.")
    update_parser.add_argument("--status", default="", help="Current task status.")
    update_parser.add_argument("--summary", default="", help="Current handoff summary.")
    update_parser.add_argument("--next-step", action="append", default=None, help="Next step. Repeat for multiple items.")
    update_parser.add_argument("--blocker", action="append", default=None, help="Current blocker. Repeat for multiple items.")
    update_parser.add_argument("--clear-blockers", action="store_true", help="Clear current blockers.")
    update_parser.add_argument("--session-task", default="", help="Override the session task name.")
    update_parser.add_argument("--session-status", default="", help="Override the session status.")
    update_parser.add_argument("--session-summary", default="", help="Override the session summary.")
    update_parser.add_argument("--output", action="append", default=None, help="Session output. Repeat for multiple items.")
    update_parser.add_argument("--changed-file", action="append", default=None, help="Changed file path. Repeat for multiple items.")
    update_parser.add_argument("--decision", default="", help="Stable decision text.")
    update_parser.add_argument("--decision-reason", default="", help="Reason for the decision.")
    update_parser.add_argument("--decision-impact", default="", help="Impact of the decision.")
    update_parser.add_argument("--todo", action="append", default=None, help="Todo to add. Repeat for multiple items.")
    update_parser.add_argument("--todo-priority", default="medium", help="Priority for todos added in this call.")
    update_parser.add_argument("--done-todo", action="append", default=None, help="Todo task text to remove from the active list.")
    update_parser.add_argument("--milestone", default="", help="Milestone event to add.")
    update_parser.add_argument("--milestone-summary", default="", help="Milestone summary.")
    update_parser.add_argument("--model", default="", help="Source model name.")
    update_parser.add_argument("--platform", default="", help="Source platform/tool.")
    update_parser.add_argument("--at", default="", help="Explicit timestamp.")
    update_parser.add_argument("--no-session", action="store_true", help="Update current state without appending recent_sessions.")
    update_parser.set_defaults(func=command_update)

    archive_parser = subparsers.add_parser("archive", help="Archive older recent sessions")
    archive_parser.add_argument("--root", default=".", help="Project root. Context files are stored in its ailog/ directory.")
    archive_parser.add_argument("--keep", type=int, default=10, help="How many recent sessions to keep in the primary file.")
    archive_parser.set_defaults(func=command_archive)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ParseError as exc:
        print(f"Parse error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
