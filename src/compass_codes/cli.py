from argparse import ArgumentParser
from pathlib import Path
import json
import sys

from .comparison import compare
from .documents import SCENARIOS, read_file, read_scenario, read_stream
from .receipt import verify
from .workflow import STAGES, WorkflowError, probe, run
from .callback_review import service as callback_review
from .callback_review.contracts import StageInputError as ReviewInputError


def decision(args):
    values = (
        read_stream(sys.stdin)
        if args.input == "-"
        else read_file(Path(args.input))
        if args.input
        else read_scenario(args.case)
    )
    return run(values, stop_at=args.stop_at, summary=args.summary)


def parser():
    cli = ArgumentParser(prog="compass_codes", description="挂钟售后配件询单解析")
    sub = cli.add_subparsers(dest="command", required=True)
    action = sub.add_parser(
        "qualify-movement", help="运行含机芯号和针轴尺寸的售后留言裁决"
    )
    case = action.add_mutually_exclusive_group()
    case.add_argument("--case", choices=SCENARIOS, default="regular")
    case.add_argument("--input")
    action.add_argument("--stop-at", choices=STAGES)
    action.add_argument("--summary", action="store_true")
    review = sub.add_parser("inspect")
    review.add_argument("stage", choices=STAGES)
    review.add_argument("--input", type=Path)
    check = sub.add_parser("verify")
    check.add_argument("receipt", type=Path)
    check.add_argument("--input", type=Path)
    amend = sub.add_parser("compare")
    amend.add_argument("original", type=Path)
    amend.add_argument("amendment", type=Path)
    review = sub.add_parser("review", help="开回访核验单或登记客户答复")
    review.add_argument("--input", type=Path)
    review.add_argument("--case", choices=SCENARIOS, default="regular")
    review.add_argument("--answer-sheet")
    review.add_argument("--mount", choices=("hanger", "screw", "clip"))
    return cli


def main(argv=None):
    task = parser().parse_args(argv)
    try:
        match task.command:
            case "qualify-movement":
                result = decision(task)
            case "inspect":
                result = probe(
                    task.stage, read_file(task.input) if task.input else None
                )
            case "compare":
                result = compare(read_file(task.original), read_file(task.amendment))
            case "review":
                if task.answer_sheet:
                    if task.mount is None:
                        raise ValueError("回访答复须用 --mount 指明一项安装方式")
                    result = callback_review.reply(
                        task.answer_sheet, {"mount": task.mount}
                    )
                else:
                    source = (
                        read_file(task.input) if task.input else read_scenario(task.case)
                    )
                    result = callback_review.open_review(source)
            case "verify":
                result = verify(
                    read_file(task.receipt),
                    read_file(task.input) if task.input else None,
                )
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    except (ValueError, TypeError, KeyError) as exc:
        if isinstance(exc, ReviewInputError):
            problem = {"code": exc.code, "stage": exc.stage, "fields": exc.fields}
        else:
            problem = exc.payload if isinstance(exc, WorkflowError) else str(exc)
        print(json.dumps({"error": problem}, ensure_ascii=False), file=sys.stderr)
        return 2
    return int(task.command == "verify" and not result["valid"])


if __name__ == "__main__":
    raise SystemExit(main())
