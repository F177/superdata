"""SuperData FastAPI application."""
from fastapi import FastAPI
from api.routers import health, company, search, stats, dashboard, gleif

app = FastAPI(
    title="SuperData API",
    description="Autonomous company intelligence: financials, graph, similarity, quality",
    version="1.0.0",
)

app.include_router(dashboard.router)
app.include_router(health.router)
app.include_router(company.router)
app.include_router(search.router)
app.include_router(stats.router)
app.include_router(gleif.router)
