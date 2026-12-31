
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth.router import router as auth_router
from app.api.chat.router import router as chat_router
from app.api.documents.router import router as documents_router
from app.api.memories.router import router as memories_router
from app.api.roles.router import router as roles_router
from app.core.config import settings

app = FastAPI(
    title="AURA AI Agent",
    description="A general-purpose personal AI assistant",
    version=settings.APP_VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix=settings.API_PREFIX)
app.include_router(chat_router, prefix=settings.API_PREFIX)
app.include_router(documents_router, prefix=settings.API_PREFIX)
app.include_router(memories_router, prefix=settings.API_PREFIX)
app.include_router(roles_router, prefix=settings.API_PREFIX)


@app.get("/")
async def root():
    return {
        "message": "Welcome to AURA",
        "status": "running"
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}
