"""Cladia HTTP application assembly; domain routes live in api_* modules."""
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from . import library
from .request_context import _window
from .item_inputs import InputError
from . import api_exports, api_genes, api_graphs, api_library, api_locks, api_mappings, api_metadata, api_results, api_sequences, api_settings, api_tools
from .project_api import router as project_router

app = FastAPI(title="Cladia")
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}  # names the page itself is opened by


def _from_this_page(request):
    """Web pages open in a browser on this PC can reach the server's port too: a
    request must name this PC as its host (a site's own name pointed at 127.0.0.1
    is refused) and, when it says which page sent it, come from Cladia's."""
    origin = request.headers.get("origin")
    return request.url.hostname in LOCAL_HOSTS and (
        not origin or origin == f"{request.url.scheme}://{request.headers.get('host')}")

@app.exception_handler(library.DestinationError)
async def destination_error(request, exc):
    return JSONResponse(status_code=400, content={"detail": str(exc)})

@app.exception_handler(InputError)
async def input_error(request, exc):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

@app.middleware("http")
async def remember_window(request: Request, call_next):
    if not _from_this_page(request):
        return JSONResponse(status_code=403, content={"detail": "Only Cladia's own window can use this server"})
    _window.set(request.headers.get("x-cladia-window"))
    response = await call_next(request)
    # The page's files are checked for changes at every load: after an update the
    # browser would otherwise keep using old copies
    response.headers.setdefault("Cache-Control", "no-cache")
    return response

app.include_router(api_locks.router)
app.include_router(api_exports.router)
app.include_router(api_genes.router)
app.include_router(api_graphs.router)
app.include_router(api_library.router)
app.include_router(api_mappings.router)
app.include_router(api_metadata.router)
app.include_router(api_results.router)
app.include_router(api_sequences.router)
app.include_router(api_settings.router)
app.include_router(api_tools.router)
app.include_router(project_router)
app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
