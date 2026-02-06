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

    response = r.json()
    print(response)
    return response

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

prompt = f""" I am teaching Java Programming Language in my Java Programming for Absolute Beginners Course.
Here are the video subtitle chunks containing video number, video title, start time in sec, 
end time in seconds, the text at the time:

{new_df[["title","number","start","end","text"]].to_json(orient = "records")}

"{incoming_query}"
User asked this question related to vedio chunks, you have to answer in a human way(don't mention the above format 
it is just for you) where and how much content is thought in this video(in which video and at what timestamp) and 
guide the users to go to the particular video.If the userr asks unrelated question, tell him you can only answer 
the questions related to this course.
"""

with open("prompt.txt","w") as f:
    f.write(prompt)

response = (inference(prompt))["response"]
print(response)

with open("response.txt","w") as f:
    f.write(response)
# for index,item in new_df.iterrows():
#     print(index, item['title'],item['number'],item['text'],item['start'],item['end'])