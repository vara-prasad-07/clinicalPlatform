"""Serve the generated example and built dashboard together on localhost."""

from fastapi.staticfiles import StaticFiles

from api.index import app

app.mount("/", StaticFiles(directory="frontend/dist", html=True), name="dashboard")
