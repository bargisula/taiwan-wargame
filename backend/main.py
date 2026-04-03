"""Taiwan Wargame System – FastAPI Application."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.scenarios import router as scenarios_router
from backend.api.simulation import router as simulation_router
from backend.api.analysis import router as analysis_router
from backend.api.intel import router as intel_router
from backend.data.database import init_db

from pathlib import Path
import json
from fastapi.responses import JSONResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup."""
    init_db()
    yield


app = FastAPI(
    title="台海兵棋推演系統",
    description="Taiwan Strait Wargame Simulation System – Phase 1: Scenario Management",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for React dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scenarios_router)
app.include_router(simulation_router)
app.include_router(analysis_router)
app.include_router(intel_router)


@app.get("/api/geojson/taiwan")
async def get_taiwan_geojson():
    """Serve Taiwan GeoJSON for map rendering."""
    # Search multiple possible locations
    candidates = [
        Path(__file__).resolve().parent.parent / "data" / "taiwan_map.geojson",
        Path.cwd() / "data" / "taiwan_map.geojson",
        Path.cwd() / "backend" / ".." / "data" / "taiwan_map.geojson",
    ]
    geojson_path = None
    for p in candidates:
        if p.exists():
            geojson_path = p
            break

    if geojson_path is None:
        searched = [str(p) for p in candidates]
        return JSONResponse({"error": "GeoJSON not found", "searched": searched}, status_code=404)

    with open(geojson_path, "r", encoding="utf-8") as f:
        return JSONResponse(json.load(f))


def _find_data_file(filename: str):
    candidates = [
        Path(__file__).resolve().parent.parent / "data" / filename,
        Path.cwd() / "data" / filename,
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


@app.get("/api/geojson/island-chain")
async def get_island_chain_geojson():
    path = _find_data_file("geography.geojson")
    if path is None:
        return JSONResponse({"error": "geography.geojson not found"}, status_code=404)
    with open(path, encoding="utf-8") as f:
        return JSONResponse(json.load(f))


@app.get("/api/geojson/island-chain/facilities")
async def get_island_chain_facilities():
    path = _find_data_file("facilities.geojson")
    if path is None:
        return JSONResponse({"error": "facilities.geojson not found"}, status_code=404)
    with open(path, encoding="utf-8") as f:
        return JSONResponse(json.load(f))


@app.get("/")
async def root():
    return {
        "system": "台海兵棋推演系統",
        "version": "1.0.0",
        "phase": 1,
        "status": "operational",
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}
