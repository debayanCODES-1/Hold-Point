from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .api import read_catalog, router
from .config import ROOT, Settings, get_settings
from .schemas import Schema
from .seed import seed_project


class HealthResponse(Schema):
    status: str
    fixture_mode: bool
    trace_id: UUID


class Frontend(StaticFiles):
    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as error:
            if error.status_code != 404 or Path(path).suffix or path.startswith(("api/", "kit/")):
                raise
            return await super().get_response("index.html", scope)


def create_app(settings: Settings | None = None, frontend_dir: Path | None = None) -> FastAPI:
    settings = settings or get_settings()
    kit = settings.kit_path

    @asynccontextmanager
    async def lifespan(application):
        from .operations import Operations

        seed_project(settings.database_url, kit)
        application.state.ops = Operations(settings)
        application.state.catalog = project = read_catalog(kit)
        application.state.anchor_codes = {a["qr_payload"] for a in project["anchors"].values()}
        application.state.media = {
            *project["photos"], *project["audio"],
            *(a["path"] for a in project["anchors"].values()),
            *(d["path"] for d in project["drawings"].values()),
        }
        try:
            yield
        finally:
            application.state.ops.close()

    app = FastAPI(title="Hold Point", version="1.0.0", lifespan=lifespan)
    app.include_router(router, prefix="/api")
    app.include_router(router, include_in_schema=False)

    @app.get("/health", response_model=HealthResponse)
    @app.get("/api/health", response_model=HealthResponse, include_in_schema=False)
    def health():
        return HealthResponse(status="ok", fixture_mode=settings.fixture_mode, trace_id=uuid4())

    @app.get("/kit/{asset:path}", include_in_schema=False)
    def media(asset: str, request: Request):
        if asset not in request.app.state.media:
            raise HTTPException(404, "Project asset was not found.")
        return FileResponse(kit / asset)

    def failure(status, message):
        return JSONResponse({"detail": message, "trace_id": str(uuid4())}, status_code=status)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request, _exc):
        return failure(422, "Check the fields and fixture references in this request.")

    @app.exception_handler(LookupError)
    async def missing(_request, _exc):
        return failure(404, "The referenced record was not found.")

    @app.exception_handler(ValueError)
    async def invalid_value(_request, exc):
        return failure(422, str(exc))

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_request, exc):
        return failure(exc.status_code, exc.detail)

    dist = frontend_dir or ROOT / "frontend" / "dist"
    if (dist / "index.html").is_file():
        app.mount("/", Frontend(directory=dist, html=True), name="frontend")
    return app


app = create_app()
