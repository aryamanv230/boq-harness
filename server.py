from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from groq import RateLimitError
from pydantic import BaseModel
from harness import start_conversation, continue_conversation, add_flutter_results
from boq_reader import read_boq, boq_file_query

app = FastAPI(title="BOQ Harness")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RateLimitError)
def rate_limit_handler(request, error):
    # Both AI models hit their free limit: send a clear message instead of a crash (500)
    return JSONResponse(
        status_code=429,
        content={"detail": "The free AI limit was reached. Please wait a few minutes and try again.",
                 "groq_message": str(error)},
    )


class Question(BaseModel):
    question: str
    boq_items: list[dict] = []     # rows of the uploaded BOQ file (sent by the app)


class ContinueRequest(BaseModel):
    model: str
    route: str
    messages: list[dict]
    tools_used: list[str]
    results: list[dict]            # [{"id": ..., "name": ..., "output": {...}}]
    boq_items: list[dict] = []


@app.get("/")
def home():
    return {"message": "BOQ harness is running"}


@app.post("/upload-boq")
async def upload_boq(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="Please upload an .xlsx Excel file.")
    data = await file.read()
    try:
        items = read_boq(data)
    except Exception as error:
        raise HTTPException(status_code=400, detail=f"Could not read the file: {error}")
    if not items:
        raise HTTPException(status_code=400, detail="No BOQ items found. The sheet needs an 'S.No.' header row.")
    return {
        "file_name": file.filename,
        "items": items,
        "summary": boq_file_query(items, "summary"),
        "check": boq_file_query(items, "check"),
    }


@app.post("/ask")
def ask(q: Question):
    return start_conversation(q.question, q.boq_items)


@app.post("/continue")
def continue_chat(req: ContinueRequest):
    add_flutter_results(req.messages, req.tools_used, req.results)
    return continue_conversation(req.model, req.route, req.messages, req.tools_used, req.boq_items)
