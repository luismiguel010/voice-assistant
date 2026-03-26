FROM python:3.10

WORKDIR /app
COPY . .

# Install ffmpeg (required by Whisper for audio processing)
RUN apt-get update && apt-get install -y ffmpeg && rm -rf /var/lib/apt/lists/*

RUN pip install -r requirements.txt

# Default to Ollama backend (change to "openai" if using OpenAI API)
ENV LLM_BACKEND=ollama
ENV OLLAMA_MODEL=llama3
ENV OLLAMA_BASE_URL=http://host.docker.internal:11434

CMD ["python", "-u", "server.py"]
