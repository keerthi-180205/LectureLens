import pandas as pd 
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np 
import joblib 
import requests


def create_embedding(text_list):
    # https://github.com/ollama/ollama/blob/main/docs/api.md#generate-embeddings
    r = requests.post("http://localhost:11434/api/embed", json={
        "model": "bge-m3",
        "input": text_list
    })

    embedding = r.json()["embeddings"] 
    return embedding

def inference(prompt):
    r = requests.post("http://localhost:11434/api/generate", json={
        "model": "llama3.2",
        "prompt": prompt,
        "stream" : False
    })

    return r.json()

df  = joblib.load('embeddings.joblib')


incoming_query = input("Ask a Question: ")
question_embedding = create_embedding([incoming_query])[0] 

# Find similarities of question_embedding with other embeddings
# print(np.vstack(df['embedding'].values))
# print(np.vstack(df['embedding']).shape)
similarities = cosine_similarity(np.vstack(df['embedding']), [question_embedding]).flatten()
# print(similarities)

top_results = 5
max_indx = similarities.argsort()[::-1][0:top_results]
# print(max_indx)

new_df = df.loc[max_indx] 
# print(new_df[["title", "number", "text"]])

def fmt_time(seconds):
    s = int(seconds)
    return f"{s // 60}:{s % 60:02d}"

display_df = new_df[["title","number","start","end","text"]].copy()
display_df["start"] = display_df["start"].apply(fmt_time)
display_df["end"] = display_df["end"].apply(fmt_time)

prompt = f"""You are a helpful Java teaching assistant for the course "Java Programming for Absolute Beginners".
Your job is to help students find where specific topics were taught in the video lectures.

Here are the most relevant video segments related to the student's question:
{display_df.to_json(orient="records")}

Student's question: "{incoming_query}"

Instructions:
- First, directly answer the student's question using the content from the video segments above
- Always mention the video number and timestamp (start - end) for every video segment referenced
- Answer in a friendly, beginner-friendly tone
- Do NOT mention JSON, chunks, or data structure to the student
- If the question is unrelated to Java or this course, politely say you can only answer questions about this course
"""


with open("prompt.txt","w") as f:
    f.write(prompt)

response = (inference(prompt))["response"]
print(response)

with open("response.txt","w") as f:
    f.write(response)
# for index,item in new_df.iterrows():
#     print(index, item['title'],item['number'],item['text'],item['start'],item['end'])