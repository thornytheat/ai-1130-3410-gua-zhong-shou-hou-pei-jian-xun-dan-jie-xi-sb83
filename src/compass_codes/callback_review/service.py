import json
import os
import tempfile
from pathlib import Path

from .algorithm import apply_answer, open_sheet
from .contracts import (
    STAGE,
    StageInputError,
    decode_answer,
    decode_opening,
    inventory,
)
from ..receipt import digest

__all__ = ["open_review", "reply", "reset_registry", "inspect", "schema"]
schema = inventory

DEFAULT_STORE = Path(
    os.environ.get("REVIEW_STORE_PATH", ".compass_review_sheets.json")
)


class ReviewRegistry:
    """按源单据登记核验单；同源再次开单会替换旧单。

    被替换的旧单保留为 superseded 且不再接受任何答复，因此迟到的答复记录
    无法改变当前单的柜台去向。状态持久化到 JSON，保证 CLI 跨进程可回访。
    """

    def __init__(self, store_path: Path | str | None = DEFAULT_STORE) -> None:
        self.store_path = Path(store_path) if store_path is not None else None
        self._sheets: dict[str, dict] = {}
        self._sources: dict[str, dict] = {}
        self._active: dict[str, str] = {}
        self._load()

    def _load(self) -> None:
        if self.store_path is None or not self.store_path.exists():
            return
        try:
            payload = json.loads(self.store_path.read_text(encoding="utf-8"))
            self._sheets = payload["sheets"]
            self._sources = payload["sources"]
            self._active = payload["active"]
        except (OSError, KeyError, json.JSONDecodeError) as exc:
            raise StageInputError(
                [{"field": "store", "kind": "unreadable"}], "REVIEW_STORE_INVALID"
            ) from exc

    def _save(self) -> None:
        if self.store_path is None:
            return
        payload = {
            "sheets": self._sheets,
            "sources": self._sources,
            "active": self._active,
        }
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=self.store_path.parent,
            delete=False,
        ) as temporary:
            json.dump(payload, temporary, ensure_ascii=False, allow_nan=False)
            staged = Path(temporary.name)
        staged.replace(self.store_path)

    def reset(self) -> None:
        self._sheets.clear()
        self._sources.clear()
        self._active.clear()
        if self.store_path is not None and self.store_path.exists():
            self.store_path.unlink()

    def open(self, values: dict) -> dict:
        sheet = open_sheet(values)
        source_key = sheet["source_sha256"]
        previous_id = self._active.get(source_key)
        if previous_id is not None:
            self._sheets[previous_id]["status"] = "superseded"
            revision = self._sheets[previous_id]["revision"] + 1
            sheet = dict(sheet)
            sheet["revision"] = revision
            sheet["supersedes"] = previous_id
            sheet["sheet_id"] = f"{sheet['sheet_id']}-r{revision}"
        self._sheets[sheet["sheet_id"]] = sheet
        self._sources[sheet["sheet_id"]] = values
        self._active[source_key] = sheet["sheet_id"]
        self._save()
        return sheet

    def reply(self, sheet_id: str, answer_values: dict) -> dict:
        answer = decode_answer(answer_values)
        if sheet_id not in self._sheets:
            raise StageInputError(
                [{"field": "sheet_id", "kind": "unknown_or_superseded"}],
                "SHEET_UNKNOWN",
            )
        source_key = self._sheets[sheet_id]["source_sha256"]
        if self._active[source_key] != sheet_id:
            raise StageInputError(
                [{"field": "sheet_id", "kind": "superseded"}],
                "SHEET_SUPERSEDED",
            )
        if self._sheets[sheet_id]["status"] != "awaiting-answer":
            raise StageInputError(
                [{"field": "sheet_id", "kind": "sheet_not_awaiting"}],
                "SHEET_CLOSED",
            )
        updated = apply_answer(self._sheets[sheet_id], self._sources[sheet_id], answer)
        self._sheets[sheet_id] = updated
        self._save()
        return updated

    def active_sheet(self, source_sha256: str) -> dict | None:
        sheet_id = self._active.get(source_sha256)
        return self._sheets[sheet_id] if sheet_id else None


REGISTRY = ReviewRegistry()


def open_review(values: dict) -> dict:
    document = decode_opening(values)
    return REGISTRY.open(document.model_dump(mode="json"))


def reply(sheet_id: str, answer_values: dict) -> dict:
    return REGISTRY.reply(sheet_id, answer_values)


def reset_registry() -> None:
    REGISTRY.reset()


def inspect(values: dict) -> dict:
    document = decode_opening(values)
    clean = document.model_dump(mode="json")
    result = open_sheet(clean)
    return dict(
        stage=STAGE,
        input_sha256=digest(clean),
        output_sha256=digest(result),
        inputs=sorted(clean),
        outputs=sorted(result),
        data=result,
    )
