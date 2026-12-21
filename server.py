from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from harness import start_conversation, continue_conversation, add_flutter_results

app = FastAPI(title="BOQ Harness")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class Question(BaseModel):
    question: str


class ContinueRequest(BaseModel):
    model: str
    route: str
    messages: list[dict]
    tools_used: list[str]
    results: list[dict]      # [{"id": ..., "name": ..., "output": {...}}]


@app.get("/")
def home():
    return {"message": "BOQ harness is running"}


@app.post("/ask")
def ask(q: Question):
    return start_conversation(q.question)


@app.post("/continue")
def continue_chat(req: ContinueRequest):
    add_flutter_results(req.messages, req.tools_used, req.results)
    return continue_conversation(req.model, req.route, req.messages, req.tools_used)