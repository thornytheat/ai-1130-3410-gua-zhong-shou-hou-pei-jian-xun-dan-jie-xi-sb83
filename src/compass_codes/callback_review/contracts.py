from collections.abc import Mapping
from typing import Self

from pydantic import BaseModel, ConfigDict, JsonValue, StrictStr, ValidationError, model_validator


POLICY = "线索不全时开回访核验单，柜台凭客户答复缩小配件检索范围，确认能否取件。"
STAGE = "callback_review"
MOUNT_TERMS = ("hanger", "screw", "clip")


class ReviewOpening(BaseModel):
    """开单请求：一份与 /api/run 同构的售后单据。"""

    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    note: StrictStr
    aliases: list[dict[str, JsonValue]]
    catalog: list[dict[str, JsonValue]]
    tolerance_um: int
    counter: StrictStr

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not self.note.strip():
            raise ValueError("售后留言不得为空")
        if not self.counter.strip():
            raise ValueError("出库柜台不能为空")
        return self


class ReviewAnswer(BaseModel):
    """回访答复：客户挂电话前只来得及答一项，多答或空答一律拒收。"""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    mount: StrictStr | None = None

    @model_validator(mode="after")
    def check_document(self) -> Self:
        answered = [name for name in ("mount",) if getattr(self, name) is not None]
        if len(answered) != 1:
            raise ValueError("每张核验单只接受一项回访答复")
        if self.mount is not None and self.mount not in MOUNT_TERMS:
            raise ValueError("回访安装方式必须是 hanger、screw 或 clip")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]], code: str = "STAGE_INPUT_REJECTED"):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields, self.code = STAGE, fields, code


def _issues(error: ValidationError) -> list[dict[str, str]]:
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
    return issues


def decode_opening(values: Mapping) -> ReviewOpening:
    try:
        return ReviewOpening.model_validate(values)
    except ValidationError as error:
        raise StageInputError(_issues(error)) from error


def decode_answer(values: Mapping) -> ReviewAnswer:
    try:
        return ReviewAnswer.model_validate(values)
    except ValidationError as error:
        raise StageInputError(_issues(error), "INVALID_ANSWER") from error


def inventory() -> dict:
    model = ReviewOpening.model_json_schema()
    answer_model = ReviewAnswer.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        answer_fields=answer_model["properties"],
        definitions=model.get("$defs", {}),
    )
