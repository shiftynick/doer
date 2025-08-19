from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..engine.context import RunContext


@dataclass
class TodoItem:
    item_id: str
    title: str
    notes: str = ""
    priority: str = "normal"
    completed: bool = False


@dataclass
class TodoList:
    list_id: str
    name: str
    items: list[TodoItem]


class TodoStore:
    def __init__(self, base: Path) -> None:
        self.base = base
        self.path = base / ".doer" / "todo.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write({"lists": {}})

    def _read(self) -> dict[str, Any]:
        with open(self.path, encoding="utf-8") as f:
            return json.load(f)

    def _write(self, data: dict[str, Any]) -> None:
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        tmp.replace(self.path)

    def create_list(self, name: str) -> str:
        data = self._read()
        list_id = str(uuid.uuid4())
        data["lists"][list_id] = {"name": name, "items": []}
        self._write(data)
        return list_id

    def add_item(self, list_id: str, title: str, notes: str = "", priority: str = "normal") -> str:
        data = self._read()
        if list_id not in data["lists"]:
            raise KeyError("list_id not found")
        item_id = str(uuid.uuid4())
        data["lists"][list_id]["items"].append(
            {
                "item_id": item_id,
                "title": title,
                "notes": notes,
                "priority": priority,
                "completed": False,
            }
        )
        self._write(data)
        return item_id

    def update_item(self, list_id: str, item_id: str, **fields: Any) -> bool:
        data = self._read()
        items = data["lists"].get(list_id, {}).get("items", [])
        for it in items:
            if it.get("item_id") == item_id:
                it.update({k: v for k, v in fields.items() if v is not None})
                self._write(data)
                return True
        raise KeyError("item_id not found")

    def delete_item(self, list_id: str, item_id: str) -> bool:
        data = self._read()
        items = data["lists"].get(list_id, {}).get("items", [])
        new_items = [it for it in items if it.get("item_id") != item_id]
        if len(new_items) == len(items):
            raise KeyError("item_id not found")
        data["lists"][list_id]["items"] = new_items
        self._write(data)
        return True

    def list_items(self, list_id: str) -> list[dict[str, Any]]:
        data = self._read()
        return list(self._ensure(data["lists"].get(list_id, {}).get("items", [])))

    def _ensure(self, items: list[dict[str, Any]]):
        yield from items


# Actions


def _store_from_ctx(ctx: RunContext) -> TodoStore:
    base = Path.cwd() if not ctx.artifacts_dir else ctx.artifacts_dir
    return TodoStore(base)


def action_todo_create_list(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    name = params["name"]
    if ctx.dry_run:
        return {"list_id": "dry-run"}
    store = _store_from_ctx(ctx)
    list_id = store.create_list(name)
    return {"list_id": list_id}


def action_todo_add_item(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    list_id = params["list_id"]
    title = params["title"]
    notes = params.get("notes", "")
    priority = params.get("priority", "normal")
    if ctx.dry_run:
        return {"item_id": "dry-run"}
    store = _store_from_ctx(ctx)
    item_id = store.add_item(list_id, title, notes, priority)
    return {"item_id": item_id}


def action_todo_update_item(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    list_id = params["list_id"]
    item_id = params["item_id"]
    fields = {k: v for k, v in params.items() if k not in ("list_id", "item_id")}
    if ctx.dry_run:
        return {"ok": True}
    store = _store_from_ctx(ctx)
    ok = store.update_item(list_id, item_id, **fields)
    return {"ok": ok}


def action_todo_complete_item(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    return action_todo_update_item({**params, "completed": True}, ctx)


def action_todo_delete_item(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    list_id = params["list_id"]
    item_id = params["item_id"]
    if ctx.dry_run:
        return {"ok": True}
    store = _store_from_ctx(ctx)
    ok = store.delete_item(list_id, item_id)
    return {"ok": ok}


def action_todo_list_items(params: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    list_id = params["list_id"]
    store = _store_from_ctx(ctx)
    items = store.list_items(list_id)
    return {"items": items}


ACTION_REGISTRY = {
    "todo.create_list": action_todo_create_list,
    "todo.add_item": action_todo_add_item,
    "todo.update_item": action_todo_update_item,
    "todo.complete_item": action_todo_complete_item,
    "todo.delete_item": action_todo_delete_item,
    "todo.list_items": action_todo_list_items,
}
