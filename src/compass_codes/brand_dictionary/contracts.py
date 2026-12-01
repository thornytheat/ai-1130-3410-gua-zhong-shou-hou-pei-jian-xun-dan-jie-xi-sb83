from collections.abc import Mapping
from typing import Self

from pydantic import BaseModel, ConfigDict, StrictStr, ValidationError, model_validator


from typing_extensions import TypedDict


POLICY = "品牌别名以独立词匹配。词相同但目录归属不同须保留品牌冲突。"
STAGE = "brand_dictionary"


class AliasesValueItem(TypedDict):
    family: StrictStr
    word: StrictStr


class BrandDictionary(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    words: list[StrictStr]
    aliases: list[AliasesValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (all(a["word"].strip() and a["family"].strip() for a in self.aliases)):
            raise ValueError("品牌词表不能含空映射")
        if not (all(a["word"].casefold().isalpha() for a in self.aliases)):
            raise ValueError("品牌别名必须是独立条目")
        if not (all(len(alias["family"]) < 100 for alias in self.aliases)):
            raise ValueError("原厂系列名称须少于一百字")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> BrandDictionary:
    try:
        return BrandDictionary.model_validate(values)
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
    model = BrandDictionary.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
