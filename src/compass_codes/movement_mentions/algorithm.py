from .contracts import MovementMentions
import re


def calculate(request: MovementMentions) -> dict:
    note = request.note
    markings = [
        {"code": m[1], "start": m.start(), "end": m.end()}
        for m in re.finditer(r"(?<![\w#])#([0-9]{2,8})(?![\w#])", note)
    ]
    words = re.findall(r"[^\W\d_]+", note.casefold())
    mount_terms = {"hanger", "screw", "clip"}
    mount_offsets = {}
    excluded_mounts = {}
    for match in re.finditer(r"[^\W\d_]+", note):
        candidate = match.group().casefold()
        if candidate in mount_terms:
            before = note[: match.start()]
            locations = (
                excluded_mounts
                if re.search(r"\b(?:not|no)\s+$", before, re.I)
                else mount_offsets
            )
            locations.setdefault(candidate, []).append(match.start())
    mounts = sorted(mount_offsets)
    return {
        "model_tags": sorted({row["code"] for row in markings}),
        "markings": markings,
        "words": words,
        "mounts": mounts,
        "mount_offsets": mount_offsets,
        "negated_mounts": excluded_mounts,
    }


def make_movement_mentions_receipt(request: MovementMentions, output: dict) -> dict:
    if not (all(row["end"] > row["start"] for row in output["markings"])):
        raise ValueError("movement_mentions 结果无法与业务输入对账")
    return {
        "movement_count": len(output["model_tags"]),
        "retained_numbered_movements": output["model_tags"],
        "mount_cues": output["mount_offsets"],
        "starts_with_zero": [
            code for code in output["model_tags"] if code.startswith("0")
        ],
        "install_style_mentions": output["mounts"],
        "model_token_endpoints": [r["end"] for r in output["markings"]],
        "customer_note_length": len(request.note),
    }
