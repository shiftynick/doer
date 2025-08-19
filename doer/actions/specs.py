ACTIONS: list[dict] = [
    {
        "name": "files.glob",
        "description": "Find files by glob in a directory (sandboxed).",
        "params": {
            "dir": {"type": "path", "required": True},
            "include": {"type": "string|array", "required": True},
            "exclude": {"type": "string|array", "required": False},
        },
        "returns": {"paths": "array[path]"},
    },
    {
        "name": "files.read",
        "description": "Read file as text (fallback to bytes hex).",
        "params": {
            "path": {"type": "path", "required": True},
            "encoding": {"type": "string", "required": False, "default": "utf-8"},
            "max_bytes": {"type": "integer", "required": False},
        },
        "returns": {"text": "string", "bytes": "hex?"},
    },
    {
        "name": "files.write",
        "description": "Write text/bytes to a file atomically.",
        "params": {
            "path": {"type": "path", "required": True},
            "text": {"type": "string", "required": False},
            "bytes": {"type": "hex", "required": False},
            "mode": {"type": "string", "required": False, "enum": ["overwrite", "append"]},
            "create_parents": {"type": "boolean", "required": False, "default": True},
        },
        "returns": {"written_bytes": "integer"},
    },
    {
        "name": "files.copy",
        "description": "Copy a file.",
        "params": {
            "src": {"type": "path", "required": True},
            "dst": {"type": "path", "required": True},
            "overwrite": {"type": "boolean", "required": False, "default": False}
        },
        "returns": {"ok": "boolean"},
    },
    {
        "name": "files.move",
        "description": "Move/rename a file.",
        "params": {
            "src": {"type": "path", "required": True},
            "dst": {"type": "path", "required": True},
            "overwrite": {"type": "boolean", "required": False, "default": False}
        },
        "returns": {"ok": "boolean"},
    },
    {
        "name": "files.delete",
        "description": "Delete a file.",
        "params": {
            "path": {"type": "path", "required": True}
        },
        "returns": {"ok": "boolean"},
    },
    {
        "name": "files.mkdir",
        "description": "Create a directory.",
        "params": {
            "path": {"type": "path", "required": True},
            "parents": {"type": "boolean", "required": False, "default": True},
            "exist_ok": {"type": "boolean", "required": False, "default": True}
        },
        "returns": {"ok": "boolean"},
    },
    {
        "name": "text.split",
        "description": "Split text into chunks.",
        "params": {
            "text": {"type": "string", "required": True},
            "by": {"type": "string|regex", "required": True},
            "max_chunks": {"type": "integer", "required": False},
        },
        "returns": {"chunks": "array[string]"},
    },
    {
        "name": "loop.chunk_files",
        "description": "Chunk text files into overlapping segments.",
        "params": {
            "paths": {"type": "array[path]", "required": True},
            "chunk_size": {"type": "integer", "required": False, "default": 1000},
            "overlap": {"type": "integer", "required": False, "default": 0},
            "encoding": {"type": "string", "required": False, "default": "utf-8"},
            "max_bytes": {"type": "integer", "required": False, "default": 2097152}
        },
        "returns": {"chunks": "array[object]"}
    },
    {
        "name": "llm.generate",
        "description": "Generate text via OpenRouter model.",
        "params": {
            "model": {"type": "string", "required": True},
            "system": {"type": "string", "required": False},
            "prompt": {"type": "string", "required": True},
            "temperature": {"type": "number", "required": False},
            "max_tokens": {"type": "integer", "required": False, "default": 800},
        },
        "returns": {"text": "string", "usage": "object?"},
    },
    {
        "name": "todo.create_list",
        "description": "Create a new todo list.",
        "params": {"name": {"type": "string", "required": True}},
        "returns": {"list_id": "string"},
    },
    {
        "name": "todo.add_item",
        "description": "Add an item to a list.",
        "params": {
            "list_id": {"type": "string", "required": True},
            "title": {"type": "string", "required": True},
            "notes": {"type": "string", "required": False},
            "priority": {"type": "string", "required": False},
        },
        "returns": {"item_id": "string"},
    },
    {
        "name": "todo.update_item",
        "description": "Update an item by id.",
        "params": {
            "list_id": {"type": "string", "required": True},
            "item_id": {"type": "string", "required": True},
            "title": {"type": "string", "required": False},
            "notes": {"type": "string", "required": False},
            "priority": {"type": "string", "required": False},
            "completed": {"type": "boolean", "required": False},
        },
        "returns": {"ok": "boolean"},
    },
    {
        "name": "todo.complete_item",
        "description": "Mark an item complete.",
        "params": {
            "list_id": {"type": "string", "required": True},
            "item_id": {"type": "string", "required": True},
        },
        "returns": {"ok": "boolean"},
    },
    {
        "name": "todo.delete_item",
        "description": "Delete an item.",
        "params": {
            "list_id": {"type": "string", "required": True},
            "item_id": {"type": "string", "required": True},
        },
        "returns": {"ok": "boolean"},
    },
    {
        "name": "todo.list_items",
        "description": "List all items in a list.",
        "params": {"list_id": {"type": "string", "required": True}},
        "returns": {"items": "array[object]"},
    },
]
