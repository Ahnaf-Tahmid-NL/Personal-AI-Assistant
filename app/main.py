
from fastapi import FastAPI

from app.api.auth.router import router as auth_router
from app.api.chat.router import router as chat_router
from app.core.config import settings

app = FastAPI(
    title="AURA AI Agent",
    description="A general-purpose personal AI assistant",
    version=settings.APP_VERSION,
)

app.include_router(auth_router, prefix=settings.API_PREFIX)
app.include_router(chat_router, prefix=settings.API_PREFIX)


@app.get("/")
async def root():
    return {
        "message": "Welcome to AURA",
        "status": "running"
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}
