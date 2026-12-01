from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, JsonValue

from .comparison import compare
from .documents import DocumentError, read_scenario
from .receipt import verify
from .workflow import STAGES, WorkflowError, probe, run
from .callback_review import service as callback_review
from .callback_review.contracts import StageInputError as ReviewInputError

app = FastAPI(title="挂钟售后配件询单解析", version="1.0.0")


class Amendment(BaseModel):
    original: dict[str, JsonValue]
    amendment: dict[str, JsonValue]


class ReviewReply(BaseModel):
    sheet_id: str
    answer: dict[str, JsonValue]


@app.exception_handler(ReviewInputError)
async def report_review_error(_, error):
    return JSONResponse(
        status_code=404 if error.code == "SHEET_UNKNOWN" else 422,
        content={"detail": {"code": error.code, "stage": error.stage, "fields": error.fields}},
    )


@app.exception_handler(WorkflowError)
async def report_error(_, error):
    return JSONResponse(
        status_code=404 if error.code == "UNKNOWN_STAGE" else 422,
        content={"detail": error.payload},
    )


@app.get("/healthz")
def health():
    return {"status": "ready", "version": app.version}


@app.get("/api/scenarios/{name}")
def scenario(name: Literal["regular", "exception"]):
    return {"case": name, "values": read_scenario(name)}


@app.exception_handler(DocumentError)
async def unavailable_sample(_, error):
    return JSONResponse({"detail": str(error)}, status_code=503)


@app.get("/api/demo/{name}")
def demo(name: Literal["regular", "exception"]):
    return run(read_scenario(name), summary=True)


app.post("/api/run")(run)


@app.post("/api/compare")
def compare_documents(document: Amendment):
    return compare(document.original, document.amendment)


@app.post("/api/verify")
def check_receipt(document: dict[str, dict[str, JsonValue]]):
    try:
        return verify(document.get("receipt", {}), document.get("source"))
    except (KeyError, ValueError, TypeError) as error:
        raise HTTPException(422, "决策单格式错误") from error


def read_stage(name):
    def inspect(document: dict[str, dict[str, JsonValue] | None]):
        return probe(name, document.get("values"))

    return inspect


for stage, service in STAGES.items():
    app.add_api_route(
        f"/api/{stage}/schema", service.schema, methods=["GET"], tags=[stage]
    )
    app.add_api_route(
        f"/api/{stage}/inspect", read_stage(stage), methods=["POST"], tags=[stage]
    )


app.add_api_route(
    "/api/callback_review/schema",
    callback_review.schema,
    methods=["GET"],
    tags=["callback_review"],
)
app.add_api_route(
    "/api/callback_review/open",
    callback_review.open_review,
    methods=["POST"],
    tags=["callback_review"],
)


@app.post("/api/callback_review/answer", tags=["callback_review"])
def answer_review(reply: ReviewReply):
    return callback_review.reply(reply.sheet_id, reply.answer)
