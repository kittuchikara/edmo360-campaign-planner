from contextlib import asynccontextmanager
from fastapi import FastAPI
from backend.routers import auth_routes,campaign_routes,recommendations,assets
from backend.database import Base, engine
from backend import models

@asynccontextmanager
async def lifespan(app: FastAPI):

    Base.metadata.create_all(bind=engine)

    yield


app = FastAPI(
    title="EDMO 360 Campaign Planner",
    lifespan=lifespan
)
app.include_router(auth_routes.router)
app.include_router(campaign_routes.router)
app.include_router(recommendations.router)
app.include_router(assets.router)

@app.get("/health")
def health():
    return {"status": "healthy"}