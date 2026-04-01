# RAG-Based AI Teaching Assistant

A RAG (Retrieval-Augmented Generation) based AI assistant that helps students find where specific topics were taught in video lectures. Built using Whisper for transcription, Ollama for embeddings and LLM inference, and cosine similarity for semantic search.

## How It Works

1. Video lectures are transcribed using OpenAI Whisper
2. Transcripts are chunked and converted to vector embeddings using `bge-m3` model via Ollama
3. When a student asks a question, it is embedded and compared against all chunks using cosine similarity
4. The most relevant chunks are passed to `llama3.2` via Ollama to generate a helpful answer with video references and timestamps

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
Place all your video files inside the `videos/` folder.  
Video filenames should follow this format:
```
<Title>--<anything> #<number> - Brain Stack <anything>.mp4
```

### Step 2 - Convert videos to MP3
```bash
python vedio_to_mp3.py
```
This will extract audio from each video and save it as an MP3 in the `audios/` folder.

### Step 3 - Transcribe MP3s to JSON
```bash
python mp3_to_json.py
```
This uses OpenAI Whisper (`medium` model) to transcribe each audio file and saves the transcript with timestamps into the `jsons/` folder.

### Step 4 - Generate Embeddings
```bash
python preprocess_json.py
```
This reads all JSON transcripts, generates vector embeddings for each chunk using `bge-m3` via Ollama, and saves everything as `embeddings.joblib`.

### Step 5 - Ask Questions
```bash
python process_incoming.py
```
Enter your question when prompted. The assistant will answer using the transcript content and tell you exactly which video and timestamp covers the topic.

## Project Structure

```
rag-based-ai/
├── videos/              # Place your video files here (not pushed to git)
├── audios/              # Generated MP3 files (not pushed to git)
├── jsons/               # Generated transcript JSON files (not pushed to git)
├── vedio_to_mp3.py      # Step 2: Convert videos to MP3
├── mp3_to_json.py       # Step 3: Transcribe MP3s to JSON
├── preprocess_json.py   # Step 4: Generate embeddings
├── process_incoming.py  # Step 5: Query the assistant
├── requirements.txt
└── README.md
```

> `embeddings.joblib` is not pushed to git as it is generated locally from your own data.
