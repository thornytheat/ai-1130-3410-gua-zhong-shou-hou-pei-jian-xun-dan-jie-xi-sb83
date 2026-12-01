from collections.abc import Mapping
from typing import Self

from pydantic import BaseModel, ConfigDict, StrictStr, ValidationError, model_validator


POLICY = "将轴径量化为整数微米，拒绝物理长度非正或两种不同的轴径。"
STAGE = "spindle_measure"


class SpindleMeasure(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    note: StrictStr

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (bool(self.note.strip())):
            raise ValueError("轴径来源不得为空")
        if not (len(self.note) <= 180):
            raise ValueError("轴径单据应控制在一百八十字符内")
        if not (not any(ord(ch) < 32 for ch in self.note)):
            raise ValueError("轴径解析不接受含隐形断行的单据")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> SpindleMeasure:
    try:
        return SpindleMeasure.model_validate(values)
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
    model = SpindleMeasure.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
