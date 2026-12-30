"""Core domain service for Check Battery Laptop (by Mira — Software Developer)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass
class Item:
    item_id: str
    title: str
    done: bool = False
    notes: str = ''
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec='seconds'))


class AppService:
    def __init__(self, storage_path: Path | None = None) -> None:
        self.storage_path = storage_path
        self._items: dict[str, Item] = {}
        self._seq = 1
        if self.storage_path and self.storage_path.exists():
            self._load()

    def add(self, title: str, notes: str = '') -> dict[str, Any]:
        clean = str(title).strip()
        if not clean:
            raise ValueError('Title cannot be empty.')
        item_id = f'CHE-{self._seq:04d}'
        self._seq += 1
        item = Item(item_id=item_id, title=clean[:160], notes=str(notes)[:500])
        self._items[item_id] = item
        self._save()
        return asdict(item)

    def list_all(self) -> list[dict[str, Any]]:
        return [asdict(i) for i in self._items.values()]

    def toggle(self, item_id: str) -> dict[str, Any]:
        if item_id not in self._items:
            raise KeyError(f'Item not found: {item_id}')
        self._items[item_id].done = not self._items[item_id].done
        self._save()
        return asdict(self._items[item_id])

    def delete(self, item_id: str) -> None:
        if item_id not in self._items:
            raise KeyError(f'Item not found: {item_id}')
        del self._items[item_id]
        self._save()

    def _save(self) -> None:
        if not self.storage_path:
            return
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = {'seq': self._seq, 'items': self.list_all()}
        self.storage_path.write_text(json.dumps(data, indent=2), encoding='utf-8')

    def _load(self) -> None:
        raw = json.loads(self.storage_path.read_text(encoding='utf-8'))
        self._seq = int(raw.get('seq', 1))
        for row in raw.get('items', []):
            item = Item(**row)
            self._items[item.item_id] = item
