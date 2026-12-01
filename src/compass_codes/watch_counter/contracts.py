from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import TypedDict


POLICY = "只对唯一最近机芯签发取件，若并列或无现货转柜台核验。"
STAGE = "watch_counter"


class CandidatesValueItem(TypedDict):
    error_um: StrictInt
    reference: StrictStr


class WatchCounter(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    candidates: list[CandidatesValueItem]
    movement_ready: StrictBool
    counter: StrictStr

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (bool(self.counter.strip())):
            raise ValueError("出库柜台不能为空")
        if not (len({r["reference"] for r in self.candidates}) == len(self.candidates)):
            raise ValueError("可取机芯不得重复")
        if not (all(r["error_um"] >= 0 for r in self.candidates)):
            raise ValueError("机芯轴径误差不可取负值")
        if not (all(bool(row["reference"].strip()) for row in self.candidates)):
            raise ValueError("出库候选必须带非空原厂备件号")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> WatchCounter:
    try:
        return WatchCounter.model_validate(values)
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
    model = WatchCounter.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
