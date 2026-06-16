#!/usr/bin/env python3
"""Deterministic context helper for task-centric handoffs."""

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
OVERVIEW_FILE = "project_overview.yaml"
LEGACY_OVERVIEW_FILE = "project_context.yaml"
TASKS_DIR = "tasks"
TASK_ARCHIVE_DIR = "archive/tasks"
ARCHIVE_FILE_SUFFIX = ".archive.yaml"
DEFAULT_MODEL = "unknown"
DEFAULT_PLATFORM = "unknown"
KNOWN_STATUSES = {"not_started", "in_progress", "blocked", "handoff_pending", "completed", "unknown"}


class ParseError(ValueError):
    """Raised when the lightweight YAML parser cannot understand the file."""


def now_timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def ensure_string(value: Any, default: str = "") -> str:
    if value is None:
        return default
    text = str(value)
    return text if text else default


def as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def normalize_status(value: Any, default: str = "unknown") -> str:
    status = ensure_string(value, default).strip().lower()
    return status if status in KNOWN_STATUSES else "unknown"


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


def normalize_task_index(item: Any) -> dict[str, Any]:
    original = item if isinstance(item, dict) else {"task_id": ensure_string(item)}
    priority = ensure_string(original.get("priority"), "medium").lower()
    if priority not in {"low", "medium", "high"}:
        priority = "medium"
    result = {
        "task_id": ensure_string(original.get("task_id")),
        "title": ensure_string(original.get("title"), ensure_string(original.get("task_id"))),
        "status": normalize_status(original.get("status")),
        "owner": ensure_string(original.get("owner")),
        "summary": ensure_string(original.get("summary")),
        "parent_task_id": ensure_string(original.get("parent_task_id")),
        "priority": priority,
        "updated_at": ensure_string(original.get("updated_at")),
    }
    return add_extras(
        result,
        original,
        ["task_id", "title", "status", "owner", "summary", "parent_task_id", "priority", "updated_at"],
    )


def normalize_task_session(item: Any) -> dict[str, Any]:
    original = item if isinstance(item, dict) else {"summary": ensure_string(item)}
    result = {
        "at": ensure_string(original.get("at")),
        "task_id": ensure_string(original.get("task_id")),
        "task": ensure_string(original.get("task")),
        "status": normalize_status(original.get("status")),
        "summary": ensure_string(original.get("summary")),
        "outputs": unique_strings(as_list(original.get("outputs"))),
        "changed_files": unique_strings(as_list(original.get("changed_files"))),
        "next_steps": unique_strings(as_list(original.get("next_steps"))),
        "source": normalize_source(original.get("source")),
    }
    return add_extras(
        result,
        original,
        ["at", "task_id", "task", "status", "summary", "outputs", "changed_files", "next_steps", "source"],
    )


def normalize_task_card(data: Any) -> dict[str, Any]:
    original = data if isinstance(data, dict) else {}
    result = {
        "task_id": ensure_string(original.get("task_id")),
        "title": ensure_string(original.get("title"), ensure_string(original.get("task_id"))),
        "parent_task_id": ensure_string(original.get("parent_task_id")),
        "owner": ensure_string(original.get("owner")),
        "status": normalize_status(original.get("status"), "not_started"),
        "summary": ensure_string(original.get("summary")),
        "next_steps": unique_strings(as_list(original.get("next_steps"))),
        "blockers": unique_strings(as_list(original.get("blockers"))),
        "recent_sessions": [normalize_task_session(item) for item in as_list(original.get("recent_sessions"))],
        "updated_at": ensure_string(original.get("updated_at")),
        "source": normalize_source(original.get("source")),
    }
    if not result["title"]:
        result["title"] = result["task_id"]
    return add_extras(
        result,
        original,
        [
            "task_id",
            "title",
            "parent_task_id",
            "owner",
            "status",
            "summary",
            "next_steps",
            "blockers",
            "recent_sessions",
            "updated_at",
            "source",
        ],
    )


def normalize_overview(data: Any) -> dict[str, Any]:
    original = data if isinstance(data, dict) else {}
    legacy_state = original.get("current_state") if isinstance(original.get("current_state"), dict) else {}
    status_source = original.get("status") if "status" in original else legacy_state.get("status")
    summary_source = original.get("summary") if "summary" in original else legacy_state.get("summary")
    next_steps_source = original.get("next_steps") if "next_steps" in original else legacy_state.get("next_steps")
    blockers_source = (
        original.get("shared_blockers")
        if "shared_blockers" in original
        else original.get("blockers")
        if "blockers" in original
        else legacy_state.get("blockers")
    )
    source_value = original.get("source") if "source" in original else legacy_state.get("source")
    result = {
        "project": ensure_string(original.get("project")),
        "context": ensure_string(original.get("context")),
        "status": normalize_status(status_source),
        "summary": ensure_string(summary_source),
        "next_steps": unique_strings(as_list(next_steps_source)),
        "shared_blockers": unique_strings(as_list(blockers_source)),
        "active_tasks": [normalize_task_index(item) for item in as_list(original.get("active_tasks"))],
        "decisions": [normalize_decision(item) for item in as_list(original.get("decisions"))],
        "todo": [normalize_todo(item) for item in as_list(original.get("todo"))],
        "milestones": [normalize_milestone(item) for item in as_list(original.get("milestones"))],
        "updated_at": ensure_string(original.get("updated_at"), ensure_string(legacy_state.get("updated_at"))),
        "source": normalize_source(source_value),
    }
    if not result["active_tasks"]:
        legacy_active = ensure_string(legacy_state.get("active_task"))
        if legacy_active:
            result["active_tasks"] = [
                normalize_task_index(
                    {
                        "task_id": legacy_active,
                        "title": legacy_active,
                        "status": result["status"],
                        "summary": result["summary"],
                        "updated_at": result["updated_at"],
                    }
                )
            ]
    return add_extras(
        result,
        original,
        [
            "project",
            "context",
            "status",
            "summary",
            "next_steps",
            "shared_blockers",
            "active_tasks",
            "decisions",
            "todo",
            "milestones",
            "updated_at",
            "source",
            "current_state",
            "recent_sessions",
            "blockers",
        ],
    )


def normalize_task_archive(data: Any, task_id: str) -> dict[str, Any]:
    original = data if isinstance(data, dict) else {}
    archive_entries = as_list(original.get("archive"))
    normalized_entries = []
    for item in archive_entries:
        entry = item if isinstance(item, dict) else {"summary": ensure_string(item)}
        normalized_entries.append(
            add_extras(
                {
                    "period": ensure_string(entry.get("period")),
                    "summary": ensure_string(entry.get("summary")),
                    "sessions": [normalize_task_session(session) for session in as_list(entry.get("sessions"))],
                },
                entry,
                ["period", "summary", "sessions"],
            )
        )
    result = {
        "task_id": ensure_string(original.get("task_id"), task_id),
        "title": ensure_string(original.get("title")),
        "archive": normalized_entries,
    }
    if not result["title"]:
        result["title"] = result["task_id"]
    return add_extras(result, original, ["task_id", "title", "archive"])


def load_overview(path: Path) -> dict[str, Any]:
    if not path.exists():
        return normalize_overview({})
    return normalize_overview(parse_yaml(path.read_text(encoding="utf-8")))


def load_task(path: Path, task_id: str) -> dict[str, Any]:
    if not path.exists():
        return normalize_task_card(
            {
                "task_id": task_id,
                "title": task_id,
                "status": "not_started",
                "summary": "",
                "next_steps": [],
                "blockers": [],
                "recent_sessions": [],
                "updated_at": "",
                "source": {"model": DEFAULT_MODEL, "platform": DEFAULT_PLATFORM},
            }
        )
    data = normalize_task_card(parse_yaml(path.read_text(encoding="utf-8")))
    if not data["task_id"]:
        data["task_id"] = task_id
    if not data["title"]:
        data["title"] = task_id
    return data


def load_task_archive(path: Path, task_id: str) -> dict[str, Any]:
    if not path.exists():
        return normalize_task_archive({}, task_id)
    return normalize_task_archive(parse_yaml(path.read_text(encoding="utf-8")), task_id)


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


def trim_task_session(session: dict[str, Any]) -> dict[str, Any]:
    return {
        "at": ensure_string(session.get("at")),
        "task_id": ensure_string(session.get("task_id")),
        "task": ensure_string(session.get("task")),
        "status": normalize_status(session.get("status")),
        "summary": ensure_string(session.get("summary")),
        "outputs": unique_strings(as_list(session.get("outputs"))),
        "changed_files": unique_strings(as_list(session.get("changed_files"))),
        "next_steps": unique_strings(as_list(session.get("next_steps"))),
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


def safe_task_name(task_id: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", ensure_string(task_id).strip())
    cleaned = cleaned.strip("._-")
    return cleaned or "task"


def find_overview_path(root: Path) -> Path:
    log_dir = root / LOG_DIR
    new_path = log_dir / OVERVIEW_FILE
    legacy_path = log_dir / LEGACY_OVERVIEW_FILE
    if new_path.exists():
        return new_path
    if legacy_path.exists():
        return legacy_path
    return new_path


def find_task_path(root: Path, task_id: str) -> Path:
    return root / LOG_DIR / TASKS_DIR / f"{safe_task_name(task_id)}.yaml"


def find_task_archive_path(root: Path, task_id: str) -> Path:
    return root / LOG_DIR / TASK_ARCHIVE_DIR / f"{safe_task_name(task_id)}{ARCHIVE_FILE_SUFFIX}"


def get_root(root_arg: str) -> Path:
    root = Path(root_arg).expanduser()
    if not root.is_absolute():
        root = Path.cwd() / root
    return root


def upsert_overview_task(overview: dict[str, Any], task: dict[str, Any]) -> dict[str, Any]:
    index = normalize_task_index(
        {
            "task_id": task.get("task_id", ""),
            "title": task.get("title", ""),
            "status": task.get("status", "unknown"),
            "owner": task.get("owner", ""),
            "summary": task.get("summary", ""),
            "parent_task_id": task.get("parent_task_id", ""),
            "updated_at": task.get("updated_at", ""),
        }
    )
    tasks = [item for item in overview.get("active_tasks", []) if item.get("task_id") != index["task_id"]]
    if index["task_id"] and index["status"] != "completed":
        tasks.append(index)
    overview["active_tasks"] = tasks
    return overview


def build_task_session(args: argparse.Namespace, task: dict[str, Any], timestamp: str, model: str, platform: str) -> dict[str, Any]:
    summary = ensure_string(args.session_summary)
    if not summary:
        summary = ensure_string(args.summary)
    if not summary:
        if args.owner and args.status:
            summary = f"Handoff to {args.owner} as {normalize_status(args.status)}"
        elif args.owner:
            summary = f"Owner updated to {args.owner}"
        elif args.status:
            summary = f"Status updated to {normalize_status(args.status)}"
        elif args.title:
            summary = f"Title updated to {args.title}"
        else:
            summary = "Task updated"
    return normalize_task_session(
        {
            "at": timestamp,
            "task_id": task.get("task_id", ""),
            "task": task.get("title", task.get("task_id", "")),
            "status": task.get("status", "unknown"),
            "summary": summary,
            "outputs": args.output or [],
            "changed_files": args.changed_file or [],
            "next_steps": args.next_step or [],
            "source": {"model": model, "platform": platform},
        }
    )


def apply_overview_updates(overview: dict[str, Any], args: argparse.Namespace, timestamp: str, model: str, platform: str, task_mode: bool) -> dict[str, Any]:
    if args.project:
        overview["project"] = args.project
    if args.context:
        overview["context"] = args.context
    if not task_mode:
        if args.status:
            overview["status"] = normalize_status(args.status)
        if args.summary:
            overview["summary"] = args.summary
        if args.next_step is not None:
            overview["next_steps"] = unique_strings(args.next_step)
        if args.blocker is not None:
            overview["shared_blockers"] = unique_strings(args.blocker)
        if args.clear_blockers:
            overview["shared_blockers"] = []
    if args.decision:
        overview.setdefault("decisions", []).append(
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
    if args.done_todo:
        overview["todo"] = remove_done_todos(overview.get("todo", []), args.done_todo)
    if args.todo:
        overview["todo"] = merge_todo_items(overview.get("todo", []), unique_strings(args.todo), args.todo_priority)
    if args.milestone:
        overview.setdefault("milestones", []).append(
            normalize_milestone(
                {
                    "at": timestamp.split(" ")[0],
                    "event": args.milestone,
                    "summary": args.milestone_summary or args.summary or "",
                }
            )
        )
    overview["updated_at"] = timestamp
    overview["source"] = normalize_source({"model": model, "platform": platform})
    return normalize_overview(overview)


def print_overview(overview: dict[str, Any]) -> int:
    print(f"Project: {overview.get('project') or 'unknown'}")
    print(f"Status: {overview.get('status') or 'unknown'}")
    print(f"Summary: {overview.get('summary') or ''}")
    print(f"Updated at: {overview.get('updated_at') or 'unknown'}")

    next_steps = overview.get("next_steps", [])
    blockers = overview.get("shared_blockers", [])
    if next_steps:
        print("Next steps:")
        for item in next_steps:
            print(f"- {item}")
    if blockers:
        print("Shared blockers:")
        for item in blockers:
            print(f"- {item}")

    active_tasks = overview.get("active_tasks", [])
    if active_tasks:
        print("Active tasks:")
        for task in active_tasks:
            print(
                f"- {task.get('task_id') or 'unknown'} | {task.get('status') or 'unknown'} | "
                f"{task.get('owner') or 'unknown'} | {task.get('title') or ''} | {task.get('summary') or ''}"
            )

    todos = overview.get("todo", [])
    if todos:
        print("Todo:")
        for item in todos:
            print(f"- [{item.get('priority', 'medium')}/{item.get('status', 'pending')}] {item.get('task', '')}")

    decisions = overview.get("decisions", [])
    if decisions:
        print("Decisions:")
        for item in decisions:
            print(f"- {item.get('at') or 'unknown'} | {item.get('decision') or ''}")

    milestones = overview.get("milestones", [])
    if milestones:
        print("Milestones:")
        for item in milestones:
            print(f"- {item.get('at') or 'unknown'} | {item.get('event') or ''} | {item.get('summary') or ''}")
    return 0


def print_task(task: dict[str, Any]) -> int:
    print(f"Task: {task.get('task_id') or 'unknown'} | {task.get('title') or ''}")
    print(f"Owner: {task.get('owner') or 'unknown'}")
    print(f"Status: {task.get('status') or 'unknown'}")
    print(f"Summary: {task.get('summary') or ''}")
    print(f"Updated at: {task.get('updated_at') or 'unknown'}")
    if task.get("parent_task_id"):
        print(f"Parent task: {task.get('parent_task_id')}")

    next_steps = task.get("next_steps", [])
    blockers = task.get("blockers", [])
    if next_steps:
        print("Next steps:")
        for item in next_steps:
            print(f"- {item}")
    if blockers:
        print("Blockers:")
        for item in blockers:
            print(f"- {item}")

    sessions = task.get("recent_sessions", [])
    if sessions:
        print("Recent sessions:")
        for session in sessions:
            print(
                f"- {session.get('at') or 'unknown'} | {session.get('task') or session.get('task_id') or 'unknown'} | "
                f"{session.get('status') or 'unknown'} | {session.get('summary') or ''}"
            )
    return 0


def print_archive(archive: dict[str, Any]) -> int:
    print(f"Task: {archive.get('task_id') or 'unknown'} | {archive.get('title') or ''}")
    print(f"Archive entries: {len(archive.get('archive', []))}")
    for entry in archive.get("archive", []):
        print(f"- {entry.get('period', 'unknown')}: {entry.get('summary', '')}")
    return 0


def command_init(args: argparse.Namespace) -> int:
    root = get_root(args.root)
    overview_path = find_overview_path(root)
    data = load_overview(overview_path)
    model = args.model or data.get("source", {}).get("model") or DEFAULT_MODEL
    platform = args.platform or data.get("source", {}).get("platform") or DEFAULT_PLATFORM
    data = apply_overview_updates(data, args, args.at or now_timestamp(), model, platform, False)
    write_yaml_file(overview_path, data)
    print(f"Initialized {overview_path}")
    return 0


def command_read(args: argparse.Namespace) -> int:
    root = get_root(args.root)
    if args.task_id:
        task_path = find_task_path(root, args.task_id)
        archive_path = find_task_archive_path(root, args.task_id)
        if args.archive:
            if not archive_path.exists():
                print(f"No archive file found at {archive_path}")
                return 1
            archive = load_task_archive(archive_path, args.task_id)
            return print_archive(archive)
        if not task_path.exists():
            print(f"No task file found at {task_path}")
            return 1
        task = load_task(task_path, args.task_id)
        return print_task(task)

    overview_path = find_overview_path(root)
    if not overview_path.exists():
        print(f"No overview file found at {overview_path}")
        return 1

    overview = load_overview(overview_path)
    return print_overview(overview)


def command_update(args: argparse.Namespace) -> int:
    root = get_root(args.root)
    timestamp = args.at or now_timestamp()

    if args.task_id:
        task_path = find_task_path(root, args.task_id)
        task = load_task(task_path, args.task_id)
        model = args.model or task.get("source", {}).get("model") or DEFAULT_MODEL
        platform = args.platform or task.get("source", {}).get("platform") or DEFAULT_PLATFORM
        if args.title:
            task["title"] = args.title
        if args.owner:
            task["owner"] = args.owner
        if args.parent_task_id is not None:
            task["parent_task_id"] = args.parent_task_id
        if args.status:
            task["status"] = normalize_status(args.status, task.get("status", "not_started"))
        if args.summary:
            task["summary"] = args.summary
        if args.next_step is not None:
            task["next_steps"] = unique_strings(args.next_step)
        if args.blocker is not None:
            task["blockers"] = unique_strings(args.blocker)
        if args.clear_blockers:
            task["blockers"] = []
        task["updated_at"] = timestamp
        task["source"] = normalize_source({"model": model, "platform": platform})

        should_add_session = not args.no_session and any(
            [
                args.title,
                args.owner,
                args.parent_task_id is not None,
                args.status,
                args.summary,
                args.session_summary,
                args.output,
                args.changed_file,
                args.next_step,
                args.blocker,
                args.clear_blockers,
            ]
        )
        if should_add_session:
            task.setdefault("recent_sessions", []).append(build_task_session(args, task, timestamp, model, platform))

        task = normalize_task_card(task)
        write_yaml_file(task_path, task)

        overview_path = find_overview_path(root)
        overview = load_overview(overview_path)
        overview = apply_overview_updates(overview, args, timestamp, model, platform, True)
        overview = upsert_overview_task(overview, task)
        write_yaml_file(overview_path, overview)

        print(f"Updated {task_path}")
        return 0

    overview_path = find_overview_path(root)
    overview = load_overview(overview_path)
    model = args.model or overview.get("source", {}).get("model") or DEFAULT_MODEL
    platform = args.platform or overview.get("source", {}).get("platform") or DEFAULT_PLATFORM
    overview = apply_overview_updates(overview, args, timestamp, model, platform, False)
    write_yaml_file(overview_path, overview)
    print(f"Updated {overview_path}")
    return 0


def command_archive(args: argparse.Namespace) -> int:
    root = get_root(args.root)
    if not args.task_id:
        print("Archive requires --task-id")
        return 1

    task_path = find_task_path(root, args.task_id)
    if not task_path.exists():
        print(f"No task file found at {task_path}")
        return 1

    task = load_task(task_path, args.task_id)
    keep = max(args.keep, 0)
    sessions = task.get("recent_sessions", [])
    if len(sessions) <= keep:
        print("No archive action needed.")
        return 0

    moving = sessions[:-keep] if keep else sessions[:]
    task["recent_sessions"] = sessions[-keep:] if keep else []
    task["updated_at"] = args.at or now_timestamp()
    task["source"] = normalize_source({"model": args.model or task["source"].get("model") or DEFAULT_MODEL, "platform": args.platform or task["source"].get("platform") or DEFAULT_PLATFORM})
    task = normalize_task_card(task)
    write_yaml_file(task_path, task)

    archive_path = find_task_archive_path(root, args.task_id)
    archive = load_task_archive(archive_path, args.task_id)
    archive_entry = {
        "period": format_period(moving),
        "summary": f"Compacted {len(moving)} session(s) from task card.",
        "sessions": [trim_task_session(item) for item in moving],
    }
    archive["archive"].append(archive_entry)
    write_yaml_file(archive_path, normalize_task_archive(archive, args.task_id))
    print(f"Archived {len(moving)} session(s) into {archive_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Context helper for project overviews and task cards.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Initialize project_overview.yaml")
    init_parser.add_argument("--root", default=".", help="Project root. Context files are stored in its ailog/ directory.")
    init_parser.add_argument("--project", default="", help="Project name.")
    init_parser.add_argument("--context", default="", help="Project background/context.")
    init_parser.add_argument("--status", default="", help="Project status.")
    init_parser.add_argument("--summary", default="", help="Project handoff summary.")
    init_parser.add_argument("--next-step", action="append", default=None, help="Next step. Repeat for multiple items.")
    init_parser.add_argument("--blocker", action="append", default=None, help="Shared blocker. Repeat for multiple items.")
    init_parser.add_argument("--clear-blockers", action="store_true", help="Clear shared blockers.")
    init_parser.add_argument("--decision", default="", help="Stable decision text.")
    init_parser.add_argument("--decision-reason", default="", help="Reason for the decision.")
    init_parser.add_argument("--decision-impact", default="", help="Impact of the decision.")
    init_parser.add_argument("--todo", action="append", default=None, help="Todo to add. Repeat for multiple items.")
    init_parser.add_argument("--todo-priority", default="medium", help="Priority for todos added in this call.")
    init_parser.add_argument("--done-todo", action="append", default=None, help="Todo task text to remove from the active list.")
    init_parser.add_argument("--milestone", default="", help="Milestone event to add.")
    init_parser.add_argument("--milestone-summary", default="", help="Milestone summary.")
    init_parser.add_argument("--model", default="", help="Source model name.")
    init_parser.add_argument("--platform", default="", help="Source platform/tool.")
    init_parser.add_argument("--at", default="", help="Explicit timestamp.")
    init_parser.set_defaults(func=command_init)

    read_parser = subparsers.add_parser("read", help="Read overview, task card, or task archive")
    read_parser.add_argument("--root", default=".", help="Project root. Context files are stored in its ailog/ directory.")
    read_parser.add_argument("--task-id", default="", help="Task ID to read.")
    read_parser.add_argument("--archive", action="store_true", help="Read the task archive instead of the task card.")
    read_parser.add_argument("--limit", type=int, default=3, help="How many recent items to show.")
    read_parser.set_defaults(func=command_read)

    update_parser = subparsers.add_parser("update", help="Update overview or task card")
    update_parser.add_argument("--root", default=".", help="Project root. Context files are stored in its ailog/ directory.")
    update_parser.add_argument("--task-id", default="", help="Task ID to update. Omit to update the overview.")
    update_parser.add_argument("--project", default="", help="Project name.")
    update_parser.add_argument("--context", default="", help="Project background/context.")
    update_parser.add_argument("--title", default="", help="Task title.")
    update_parser.add_argument("--owner", default="", help="Task owner.")
    update_parser.add_argument("--parent-task-id", default=None, help="Parent task ID.")
    update_parser.add_argument("--status", default="", help="Current status.")
    update_parser.add_argument("--summary", default="", help="Handoff summary.")
    update_parser.add_argument("--next-step", action="append", default=None, help="Next step. Repeat for multiple items.")
    update_parser.add_argument("--blocker", action="append", default=None, help="Current blocker. Repeat for multiple items.")
    update_parser.add_argument("--clear-blockers", action="store_true", help="Clear current blockers.")
    update_parser.add_argument("--session-summary", default="", help="Override the appended task session summary.")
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
    update_parser.add_argument("--no-session", action="store_true", help="Update task card without appending recent_sessions.")
    update_parser.set_defaults(func=command_update)

    archive_parser = subparsers.add_parser("archive", help="Archive older task sessions")
    archive_parser.add_argument("--root", default=".", help="Project root. Context files are stored in its ailog/ directory.")
    archive_parser.add_argument("--task-id", default="", help="Task ID to archive.")
    archive_parser.add_argument("--keep", type=int, default=10, help="How many recent sessions to keep in the task card.")
    archive_parser.add_argument("--model", default="", help="Source model name.")
    archive_parser.add_argument("--platform", default="", help="Source platform/tool.")
    archive_parser.add_argument("--at", default="", help="Explicit timestamp.")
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
