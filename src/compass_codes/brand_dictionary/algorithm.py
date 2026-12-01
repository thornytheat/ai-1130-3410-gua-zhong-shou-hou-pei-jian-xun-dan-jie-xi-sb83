from .contracts import BrandDictionary
from collections import defaultdict


def calculate(request: BrandDictionary) -> dict:
    words = request.words
    aliases = request.aliases
    index = defaultdict(set)
    for alias in aliases:
        index[alias["word"].casefold()].add(alias["family"])
    matched = [
        {"word": token, "matched": sorted(index[token])}
        for token in sorted(set(words))
        if token in index
    ]
    families = sorted({name for row in matched for name in row["matched"]})
    return {
        "families": families,
        "alias_evidence": matched,
        "brand_state": "unique"
        if len(families) == 1
        else "ambiguous"
        if families
        else "unknown",
    }


def make_brand_dictionary_receipt(request: BrandDictionary, output: dict) -> dict:
    if not (output["brand_state"] != "unique" or len(output["families"]) == 1):
        raise ValueError("brand_dictionary 结果无法与业务输入对账")
    return {
        "matched_tokens": len(output["alias_evidence"]),
        "admissible_brand_families": output["families"],
        "matched_alias_tokens": [row["word"] for row in output["alias_evidence"]],
        "selected_family": output["families"][0]
        if output["brand_state"] == "unique"
        else None,
        "fuzzy_mapping_is_blocked": output["brand_state"] == "ambiguous",
        "reference_tokens_consulted": len(request.words),
        "terms_in_brand_register": len({a["word"].casefold() for a in request.aliases}),
    }
