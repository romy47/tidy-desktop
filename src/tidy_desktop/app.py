"""Creates the FastAPI app and plugs in each feature's router."""

from fastapi import FastAPI

from tidy_desktop import __version__
from tidy_desktop.files.router import router as files_router
from tidy_desktop.health.router import router as health_router

app = FastAPI(title="tidy-desktop", version=__version__)
app.include_router(health_router)
app.include_router(files_router)
