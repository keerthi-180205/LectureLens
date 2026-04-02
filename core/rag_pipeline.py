import joblib
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from pathlib import Path

from core.process_incoming import create_embedding, inference

BASE_DIR = Path(__file__).resolve().parent.parent


def ask_question(question: str):

    # 1. Load embeddings
    df = joblib.load(BASE_DIR / "data" / "embeddings.joblib")

    # 2. Convert question → embedding
    question_embedding = create_embedding([question])[0]

    # 3. Similarity search
    similarities = cosine_similarity(
        np.vstack(df['embedding']),
        [question_embedding]
    ).flatten()

    # 4. Get top results
    top_k = 5
    idx = similarities.argsort()[::-1][:top_k]
    new_df = df.loc[idx]

    # 5. Build context
    def fmt_time(seconds):
        s = int(seconds)
        return f"{s // 60}:{s % 60:02d}"

    context = ""
    references = []
    for _, row in new_df.iterrows():
        context += f"""
Video {row['number']} - {row['title']}
Time: {fmt_time(row['start'])} to {fmt_time(row['end'])}
Content: {row['text']}
"""
        references.append({
            "video": str(row['number']),
            "title": row['title'],
            "timestamp": f"{fmt_time(row['start'])}-{fmt_time(row['end'])}"
        })

    # 6. Create prompt
    prompt = f"""
You are a Java instructor. Answer the question using ONLY the context below.
Give a short and clear explanation. Do NOT mention video numbers or timestamps in your answer.
If answer not found, say: Not found in course.

CONTEXT:
{context}

QUESTION:
{question}
"""

    # 7. LLM call
    answer = inference(prompt)["response"]

    return {"answer": answer, "references": references}