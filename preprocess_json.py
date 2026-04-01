import requests
import os
import json
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
import joblib
def create_embedding(text_list):
    r = requests.post("http://localhost:11434/api/embed", json={
        "model": "bge-m3",
        "input": text_list
    })
    
    response = r.json()
    
    if "error" in response:
        raise ValueError(f"API Error: {response['error']}")
    
    return response["embeddings"]


jsons = os.listdir("jsons")  # List all the jsons 
my_dicts = []
chunk_id = 0




for json_file in jsons:
    with open(f"jsons/{json_file}") as f:
        content = json.load(f)
    print(f"Creating Embeddings for {json_file}")
    
    try:
        chunks_clean = [c for c in content['chunks'] if c.get('text') and str(c['text']).strip()]
        content['chunks'] = chunks_clean
        embeddings = create_embedding([c['text'] for c in chunks_clean])
           
        for i, chunk in enumerate(chunks_clean):
            chunk['chunk_id'] = chunk_id
            chunk['embedding'] = embeddings[i]
            chunk_id += 1
            my_dicts.append(chunk)
    except ValueError as e:
        print(f"Skipping {json_file}: {e}")
        continue

df = pd.DataFrame.from_records(my_dicts)
# print(df)

#loading and saving  df using joblib
joblib.dump(df,"embeddings.joblib")
