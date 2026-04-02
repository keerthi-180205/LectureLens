# RAG-Based AI Teaching Assistant

A RAG (Retrieval-Augmented Generation) based AI assistant that helps students find where specific topics were taught in Java video lectures. Built using Whisper for transcription, Ollama for embeddings and LLM inference, and cosine similarity for semantic search.

## How It Works

1. Video lectures are transcribed using OpenAI Whisper
2. Transcripts are chunked and converted to vector embeddings using `bge-m3` model via Ollama
3. When a student asks a question, it is embedded and compared against all chunks using cosine similarity
4. The most relevant chunks are passed to `llama3.2` via Ollama to generate a helpful answer with video references and timestamps
5. A FastAPI backend exposes the RAG pipeline as an API
6. A Streamlit frontend lets students interact with the assistant via a web UI

## Prerequisites

- Python 3.8+
- [ffmpeg](https://ffmpeg.org/download.html) installed and added to PATH
- [Ollama](https://ollama.com/download) installed and running locally

### Pull required Ollama models

```bash
ollama pull bge-m3
ollama pull llama3.2
```

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Step 1 - Collect your videos
Place all your video files inside the `data/videos/` folder.
Video filenames should follow this format:
```
<Title>--<anything> #<number> - Brain Stack <anything>.mp4
```

### Step 2 - Convert videos to MP3
```bash
python core/vedio_to_mp3.py
```
Extracts audio from each video and saves it as an MP3 in `data/audios/`.

### Step 3 - Transcribe MP3s to JSON
```bash
python core/mp3_to_json.py
```
Uses OpenAI Whisper (`medium` model) to transcribe each audio file and saves the transcript with timestamps into `data/jsons/`.

### Step 4 - Generate Embeddings
```bash
python core/preprocess_json.py
```
Reads all JSON transcripts, generates vector embeddings using `bge-m3` via Ollama, and saves everything as `data/embeddings.joblib`.

### Step 5 - Start the API
```bash
uvicorn api.main:app --reload
```
Starts the FastAPI backend at `http://localhost:8000`.

### Step 6 - Start the Frontend
```bash
python -m streamlit run frontend/app.py
```
Opens the Streamlit web UI where students can ask questions.

## API

### POST /ask

**Request:**
```json
{
  "question": "What is method overloading?"
}
```

**Response:**
```json
{
  "answer": "Method overloading allows multiple methods with the same name but different parameters...",
  "references": [
    {
      "video": "23",
      "title": "Method Overloading",
      "timestamp": "0:10-0:13"
    }
  ]
}
```

## Project Structure

```
rag-based-ai/
├── api/
│   └── main.py              # FastAPI backend
├── core/
│   ├── vedio_to_mp3.py      # Step 2: Convert videos to MP3
│   ├── mp3_to_json.py       # Step 3: Transcribe MP3s to JSON
│   ├── preprocess_json.py   # Step 4: Generate embeddings
│   ├── process_incoming.py  # Ollama API helpers
│   └── rag_pipeline.py      # RAG logic
├── data/
│   ├── videos/              # Place your video files here (not pushed to git)
│   ├── audios/              # Generated MP3 files (not pushed to git)
│   ├── jsons/               # Generated transcript JSON files (not pushed to git)
│   └── embeddings.joblib    # Generated embeddings (not pushed to git)
├── frontend/
│   └── app.py               # Streamlit web UI
├── requirements.txt
└── README.md
```

> `data/` folder contents are not pushed to git as they are generated locally from your own data.
