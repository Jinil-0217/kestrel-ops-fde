from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from app.agent import run_agent

app = FastAPI(title="KestrelOps FDE Copilot API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=3, description="User question for KestrelOps")
    user_role: Literal["support_l1", "admin"] = Field(
        default="support_l1", description="RBAC role for tool & doc access"
    )


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "kestrel-ops-backend"}


@app.post("/chat")
def chat_endpoint(payload: ChatRequest):
    try:
        return run_agent(user_query=payload.query, user_role=payload.user_role)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

"docker run --rm -p 8000:8000 --env-file .env -e POSTGRES_HOST=host.docker.internal kestrelops-backend:local"
"To start the app"