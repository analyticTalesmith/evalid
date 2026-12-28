"""Local HTTP API and static interface for the labelling tool (DR-0017).

Bound to 127.0.0.1 by the caller. Every response refuses foreign Host headers (DNS
rebinding) and every change needs the tool's own request header (cross-site posts).
"""

from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from evalid.adapters.labelling_csv import RatingsFileChangedError
from evalid.application.labelling import LabellingService
from evalid.domain.labelling import RaterQueue

TOOL_HEADER = "x-evalid"
TOOL_HEADER_VALUE = "label"
SAFE_METHODS = frozenset({"GET", "HEAD"})
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
BUILD_HINT = (
    "The labelling interface is not built. In a checkout of the repository, run `npm ci` and "
    "`npm run build` in labelling-ui/, then start `evalid label` again. The API under "
    "/api works without it."
)


class LabelChange(BaseModel):
    rater: str
    case_id: str
    label: str | None
    notes: str = ""


class ReferenceChange(BaseModel):
    case_id: str
    label: str | None
    notes: str = ""


def create_labelling_app(
    service: LabellingService, *, static_dir: Path | None, port: int
) -> FastAPI:
    app = FastAPI(title="evalid labelling", docs_url=None, redoc_url=None, openapi_url=None)
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @app.middleware("http")
    async def guard(  # pyright: ignore[reportUnusedFunction]
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.headers.get("host", "").lower() not in allowed_hosts:
            response: Response = PlainTextResponse("Unknown host.", status_code=400)
        elif _too_large(request):
            response = PlainTextResponse("Request body too large.", status_code=413)
        elif (
            request.method not in SAFE_METHODS
            and request.headers.get(TOOL_HEADER) != TOOL_HEADER_VALUE
        ):
            response = PlainTextResponse("Changes need the labelling tool's header.", 403)
        else:
            try:
                response = await call_next(request)
            except ValueError as error:
                response = JSONResponse({"detail": str(error)}, status_code=400)
            except KeyError as error:
                response = JSONResponse({"detail": str(error.args[0])}, status_code=404)
            except OSError as error:
                response = JSONResponse({"detail": _not_saved(error)}, status_code=409)
        response.headers.update(SECURITY_HEADERS)
        return response

    @app.get("/api/session")
    def session() -> dict[str, object]:  # pyright: ignore[reportUnusedFunction]
        setup = service.setup
        return {
            "labels": list(setup.labels),
            "dimension": setup.dimension,
            "adjudicator": setup.adjudicator,
            "cases": service.case_count,
        }

    @app.get("/api/queue")
    def queue(rater: str) -> dict[str, object]:  # pyright: ignore[reportUnusedFunction]
        return _queue(service.queue(rater))

    @app.get("/api/case")
    def case(rater: str, case_id: str) -> dict[str, object]:  # pyright: ignore[reportUnusedFunction]
        view = service.case(rater, case_id)
        return {
            "case_id": view.case_id,
            "content": view.content,
            "label": view.label,
            "notes": view.notes,
        }

    @app.put("/api/label")
    def label(change: LabelChange) -> dict[str, object]:  # pyright: ignore[reportUnusedFunction]
        return _queue(service.record(change.rater, change.case_id, change.label, change.notes))

    @app.get("/api/adjudication")
    def adjudication() -> dict[str, object]:  # pyright: ignore[reportUnusedFunction]
        return {
            "items": [
                {
                    "case_id": item.case_id,
                    "content": item.content,
                    "case_type": item.case_type,
                    "ratings": [
                        {"rater": r.rater, "label": r.label, "notes": r.notes} for r in item.ratings
                    ],
                    "agreed": item.agreed,
                    "reference": item.reference,
                    "reference_notes": item.reference_notes,
                }
                for item in service.adjudication()
            ]
        }

    @app.put("/api/reference")
    def reference(change: ReferenceChange) -> dict[str, object]:  # pyright: ignore[reportUnusedFunction]
        service.adjudicate(change.case_id, change.label, change.notes)
        return {"case_id": change.case_id, "reference": change.label}

    @app.post("/api/adopt-agreed")
    def adopt_agreed() -> dict[str, int]:  # pyright: ignore[reportUnusedFunction]
        return {"adopted": service.adopt_agreed()}

    if static_dir is not None and (static_dir / "index.html").is_file():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="interface")
    else:

        @app.get("/")
        def missing_interface() -> PlainTextResponse:  # pyright: ignore[reportUnusedFunction]
            return PlainTextResponse(BUILD_HINT, status_code=503)

    return app


def _not_saved(error: OSError) -> str:
    if isinstance(error, RatingsFileChangedError):
        return f"Not saved: {error}."
    return f"Not saved: {error}. Close the ratings file in other programs and try again."


def _queue(queue: RaterQueue) -> dict[str, object]:
    return {
        "rater": queue.rater,
        "order": list(queue.order),
        "labelled": queue.labelled,
        "new": queue.new,
    }


MAX_BODY_BYTES = 1024 * 1024  # a label and a one-line note need far less (DR-0038)


def _too_large(request: Request) -> bool:
    """Refuse bodies over the limit, and bodies of unknown length, before reading them."""
    if request.method in SAFE_METHODS:
        return False
    length = request.headers.get("content-length")
    if length is None:
        return request.headers.get("transfer-encoding") is not None
    return not length.isdigit() or int(length) > MAX_BODY_BYTES
