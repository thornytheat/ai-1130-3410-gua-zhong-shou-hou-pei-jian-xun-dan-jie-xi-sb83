from collections.abc import Mapping
from typing import Self

from pydantic import BaseModel, ConfigDict, StrictStr, ValidationError, model_validator


POLICY = "抽取带井号的机芯标记，只把独立品牌词和安装词作为可消歧输入。"
STAGE = "movement_mentions"


class MovementMentions(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    note: StrictStr

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (0 < len(self.note.strip()) <= 180):
            raise ValueError("售后留言须为一至一百八十个字符")
        if not (self.note.isprintable()):
            raise ValueError("售后单中不可包含控制字符")
        if not (not any(ord(ch) < 32 for ch in self.note)):
            raise ValueError("听写接单正文不支持控制字符")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> MovementMentions:
    try:
        return MovementMentions.model_validate(values)
    except ValidationError as error:
        issues = [
            dict(
                field=".".join(map(str, item["loc"])) or "business_data",
                kind=item["type"],
            )
            for item in error.errors(
                include_input=False, include_context=False, include_url=False
            )
        ]
        for item, issue in zip(error.errors(include_input=False), issues, strict=True):
            if not item["loc"]:
                issue["detail"] = item["msg"]
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = MovementMentions.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
