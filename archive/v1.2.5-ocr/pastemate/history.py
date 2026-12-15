"""剪贴板历史：内存列表 + 本地缓存持久化。"""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QImage

from .clipboard import ClipItem
from .config import HISTORY_DIR


class History(QObject):
    changed = Signal()

    def __init__(self, limit: int = 80) -> None:
        super().__init__()
        self.limit = limit
        self._items: list[ClipItem] = []
        self._recent: list[str] = []

    # ---------- 基础 ----------
    def items(self) -> list[ClipItem]:
        return list(self._items)

    def is_duplicate_recent(self, digest: str, window: int) -> bool:
        if window <= 0:
            return False
        return digest in self._recent[-window:]

    def add(self, item: ClipItem) -> bool:
        # 图片按像素去重：复制一张图时剪贴板常分两步写入（先文件路径、后图像），
        # 两次数值不同但图是同一张，不能记成两条
        ikey = item.image_key() if item.image is not None else ""
        for old in self._items[:5]:
            if ikey and old.image is not None and old.image_key() == ikey:
                return False
            if not ikey and old.digest == item.digest:
                return False
        if any(i.digest == item.digest for i in self._items[:3]):
            return False
        self._items.insert(0, item)
        self._recent.append(item.digest)
        if len(self._recent) > 50:
            self._recent = self._recent[-50:]
        del self._items[self.limit :]
        self._persist(item)
        self._prune_disk()
        self.changed.emit()
        return True

    def remove(self, item: ClipItem) -> None:
        if item in self._items:
            self._items.remove(item)
            self._delete_disk(item.digest)
            self.changed.emit()

    def toggle_star(self, item: ClipItem) -> bool:
        """切换收藏状态并写盘，返回最新状态。"""
        item.starred = not bool(getattr(item, "starred", False))
        self._persist(item)
        self.changed.emit()
        return item.starred

    def clear(self) -> None:
        self._items.clear()
        for f in HISTORY_DIR.glob("*"):
            try:
                f.unlink()
            except Exception:
                pass
        self.changed.emit()

    # ---------- 持久化 ----------
    def _meta_path(self, digest: str) -> Path:
        return HISTORY_DIR / f"{digest}.json"

    def _img_path(self, digest: str) -> Path:
        return HISTORY_DIR / f"{digest}.png"

    def _persist(self, item: ClipItem) -> None:
        try:
            meta = {
                "kind": item.kind,
                "created": item.created.isoformat(),
                "digest": item.digest,
                "ext": item.ext,
                "label": item.label,
                "text": item.text[:200_000],
                "html": item.html[:100_000],
                "files": item.files,
                "has_image": item.image is not None,
                "starred": bool(getattr(item, "starred", False)),
            }
            self._meta_path(item.digest).write_text(
                json.dumps(meta, ensure_ascii=False), "utf-8"
            )
            if item.image is not None:
                img = item.image
                if img.width() > 1600 or img.height() > 1600:
                    img = img.scaled(1600, 1600, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                img.save(str(self._img_path(item.digest)), "PNG")
        except Exception:
            pass

    def _delete_disk(self, digest: str) -> None:
        for p in (self._meta_path(digest), self._img_path(digest)):
            try:
                p.unlink()
            except Exception:
                pass

    def _prune_disk(self) -> None:
        keep = {i.digest for i in self._items}
        for f in HISTORY_DIR.glob("*"):
            if f.stem not in keep:
                try:
                    f.unlink()
                except Exception:
                    pass

    def load_from_disk(self) -> None:
        from datetime import datetime

        restored: list[ClipItem] = []
        for meta_file in HISTORY_DIR.glob("*.json"):
            try:
                meta = json.loads(meta_file.read_text("utf-8"))
                digest = meta.get("digest") or meta_file.stem
                item = ClipItem(
                    kind=meta.get("kind", "text"),
                    text=meta.get("text", ""),
                    html=meta.get("html", ""),
                    files=meta.get("files", []),
                    digest=digest,
                    ext=meta.get("ext", "txt"),
                    label=meta.get("label", ""),
                    starred=bool(meta.get("starred", False)),
                )
                item.created = datetime.fromisoformat(meta.get("created"))
                img_path = self._img_path(digest)
                if meta.get("has_image") and img_path.exists():
                    item.image = QImage(str(img_path))
                restored.append(item)
            except Exception:
                continue
        restored.sort(key=lambda i: i.created, reverse=True)
        self._items = restored[: self.limit]
        self.changed.emit()
