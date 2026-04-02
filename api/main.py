from fastapi import FastAPI
from pydantic import BaseModel
from core.rag_pipeline import ask_question

app = FastAPI()

# Step 1 model: define input structure
class Query(BaseModel):
    question: str

# Step 2 endpoint
@app.post("/ask")
def ask(query: Query):
    return ask_question(query.question)