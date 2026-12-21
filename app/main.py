
from fastapi import FastAPI

app = FastAPI(
    title="AURA AI Agent",
    description="A general-purpose personal AI assistant",
    version="0.1.0",
)


@app.get("/")
async def root():
    return {
        "message": "Welcome to AURA",
        "status": "running"
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}
