from app.backend.routers import elevation
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.backend.routers import maps
from database.connection import get_connection
from app.backend.routers import journeys
from app.backend.routers import (
    stations,
    analytics,
    recommendations
)


app = FastAPI(
    title="EV Highway Intelligence API",
    description=(
        "Highway Range Anxiety and Dynamic "
        "Queue Re-Routing Engine for the "
        "Pune-Mumbai corridor."
    ),
    version="1.0.0"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"]
)


app.include_router(stations.router)
app.include_router(analytics.router)
app.include_router(recommendations.router)
app.include_router(maps.router)
app.include_router(elevation.router)
app.include_router(journeys.router)
@app.get("/", tags=["System"])
def root():

    return {
        "project": "EV Highway Intelligence",
        "version": "1.0.0",
        "status": "running",
        "route": "Pune-Mumbai",
        "mode": "Research Prototype",
        "documentation": "/docs"
    }


@app.get("/health", tags=["System"])
def health_check():

    connection = None

    try:

        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute("SELECT 1")

        cursor.fetchone()

        cursor.close()

        return {
            "api": "healthy",
            "database": "connected"
        }

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Database connection unavailable."
        )

    finally:

        if connection is not None:
            connection.close()
