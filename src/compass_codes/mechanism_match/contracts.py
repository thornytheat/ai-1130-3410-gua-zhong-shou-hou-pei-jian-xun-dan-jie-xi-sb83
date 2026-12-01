from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import TypedDict


POLICY = "核对完整的型号品牌与安装方式，只在同族机芯内按轴径误差排序。"
STAGE = "mechanism_match"


class CatalogValueItem(TypedDict):
    axis_um: StrictInt
    code: StrictStr
    family: StrictStr
    mount: StrictStr
    reference: StrictStr


class MechanismMatch(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    axis_um: StrictInt
    model_tags: list[StrictStr]
    mounts: list[StrictStr]
    brand_state: StrictStr
    families: list[StrictStr]
    catalog: list[CatalogValueItem]
    tolerance_um: StrictInt
    # 量化前的精确轴径（微米）；缺省时按整数轴径判定，保持旧单据可重放。
    exact_axis_um: float | int | None = Field(default=None)
    # 留言中明确否认的安装方式，对应备件一律不得进入候选范围。
    # 流水线传入 movement_mentions 的 {mount: offsets} 映射；独立调用可传名称列表。
    negated_mounts: list[StrictStr] | dict[StrictStr, list[StrictInt]] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (
            self.tolerance_um >= 0
            and len({c["reference"] for c in self.catalog}) == len(self.catalog)
        ):
            raise ValueError("容差不得负，目录编号须唯一")
        if not (all(r["axis_um"] > 0 for r in self.catalog)):
            raise ValueError("目录轴径必须是正微米数")
        if not (self.axis_um is None or self.axis_um > 0):
            raise ValueError("客户轴径必须是正微米数")
        if not (all(code.isdecimal() for code in self.model_tags)):
            raise ValueError("保留数字机芯原厂编码")
        if not (
            all(
                len(item["code"]) <= 8 and item["code"].isdigit()
                for item in self.catalog
            )
        ):
            raise ValueError("配件目录必须保存有效型号编码")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> MechanismMatch:
    try:
        return MechanismMatch.model_validate(values)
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
    model = MechanismMatch.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
