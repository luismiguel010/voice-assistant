# Voice Assistant

Personal voice assistant powered by AI: **Whisper** (speech-to-text), **gTTS** (text-to-speech), and **Ollama/OpenAI** (LLM).

Built as part of the IBM/Coursera course "Create a Voice Assistant with OpenAI's GPT-3 and IBM Watson", adapted to run 100% locally without IBM Watson dependencies.

## What it does

A web-based voice assistant that:
1. Takes voice input from your microphone (or typed text)
2. Converts speech to text using Whisper (local)
3. Sends the text to an LLM (Ollama or OpenAI) to generate a response
4. Converts the response to speech using gTTS
5. Plays the audio back and displays the text

## Architecture

```
User speaks into microphone
    |
script.js records audio with MediaRecorder
    |
POST /speech-to-text (audio bytes)
    |
worker.speech_to_text() --> Whisper transcribes --> "What is the capital of France?"
    |
script.js receives text, displays it on screen
    |
POST /process-message {userMessage: "What is...", voice: "default"}
    |
worker.openai_process_message() --> Ollama/llama3 --> "The capital of France is Paris."
    |
worker.text_to_speech() --> gTTS generates MP3
    |
server.py encodes audio as base64, returns JSON
    |
script.js displays text + plays MP3 audio
```

## Tech stack

| Component | Original (IBM Lab) | Local replacement |
|---|---|---|
| Speech-to-Text | IBM Watson STT | [OpenAI Whisper](https://github.com/openai/whisper) (local, free) |
| Text-to-Speech | IBM Watson TTS | [gTTS](https://github.com/pndurette/gTTS) (Google TTS, free) |
| LLM | OpenAI GPT (lab-provided key) | [Ollama](https://ollama.com/) + llama3 (local, free) or OpenAI API |
| Backend | Python Flask | Python Flask (unchanged) |
| Frontend | HTML/CSS/JS + Bootstrap + jQuery | Same (unchanged) |

## Prerequisites

- **Python 3.10+**
- **ffmpeg** (required by Whisper for audio processing)
- **Ollama** (for local LLM) or an OpenAI API key

### Install prerequisites on macOS

```bash
# ffmpeg
brew install ffmpeg

# Ollama
brew install ollama
brew services start ollama
ollama pull llama3
```

### Install prerequisites on Ubuntu/Debian

```bash
# ffmpeg
sudo apt-get update && sudo apt-get install -y ffmpeg

# Ollama
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3
```

## Getting started

### 1. Clone the repo

```bash
git clone https://github.com/luismiguel010/voice-assistant.git
cd voice-assistant
```

### 2. Create a virtual environment and install dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Make sure Ollama is running

```bash
# Start Ollama if it's not already running
brew services start ollama  # macOS
# or
ollama serve                # any OS, runs in foreground
```

### 4. Run the application

```bash
source venv/bin/activate
python -u server.py
```

Open **http://localhost:8000** in your browser.

### Using OpenAI instead of Ollama

If you prefer to use OpenAI's API:

```bash
export LLM_BACKEND=openai
export OPENAI_API_KEY=sk-your-key-here
export OPENAI_MODEL=gpt-4o-mini  # optional, defaults to gpt-4o-mini
python -u server.py
```

## Running with Docker

```bash
docker build . -t voice-assistant
docker run -p 8000:8000 voice-assistant
```

> Note: When using Docker with Ollama running on the host, the Dockerfile already sets
> `OLLAMA_BASE_URL=http://host.docker.internal:11434` so the container can reach Ollama.

## How the code works

### `worker.py` - The core logic

This file contains the 3 functions that do the heavy lifting. The server calls these when it needs something done.

#### Configuration (lines 1-19)

- `whisper.load_model("base")` loads the Whisper model **once** at startup. Available sizes: `tiny` < `base` < `small` < `medium` < `large`. "base" is a good balance between speed and accuracy.
- `LLM_BACKEND`, `OLLAMA_MODEL`, `OLLAMA_BASE_URL` are read from environment variables with sensible defaults. This lets you switch backends without touching code.
- The OpenAI client is only imported and created if `LLM_BACKEND=openai`, so it won't fail if you don't have the API key.

#### `speech_to_text(audio_binary)`

```
Microphone audio (bytes) --> temp .webm file --> Whisper transcribes --> text
```

1. The browser sends audio as raw bytes. Whisper needs a file, so we save it to a temporary `.webm` file.
2. `whisper_model.transcribe(tmp_path)` analyzes the audio and returns a dict with the `"text"` key.
3. `finally: os.unlink(tmp_path)` deletes the temp file **always**, even if there was an error.

#### `text_to_speech(text, voice="")`

```
Text + language --> gTTS generates MP3 --> read bytes --> return audio binary
```

1. Maps the user's voice option to a language code (gTTS uses language codes, not named voices like Watson).
2. gTTS can only save to a file, so we save to a temp file, read the bytes, then delete it.
3. Returns raw MP3 bytes to the server.

#### `openai_process_message(user_message)`

```
User message --> system prompt + message --> LLM responds --> response text
```

- The system `prompt` defines the assistant's personality. This is **prompt engineering**: the same model can be an assistant, therapist, mechanic, etc., just by changing this text.
- Uses the standard chat message format: `"system"` role for invisible instructions, `"user"` role for the user's message.
- **Ollama branch**: Makes an HTTP POST to Ollama's REST API. `"stream": False` tells Ollama to return the complete response at once instead of token by token.
- **OpenAI branch**: Uses the official OpenAI library. `choices[0].message.content` extracts the text from OpenAI's nested response structure.

---

### `server.py` - The router

This file is the **entry point**. It connects the frontend (browser) to the worker functions.

#### Setup (lines 1-9)

- Imports the 3 worker functions. The server only handles *receiving and responding to HTTP*, not AI logic.
- `Flask(__name__)` creates the web application.
- `CORS(app, origins="*")` allows any origin to make requests. Without this, the browser would block AJAX calls for security.

#### Route `GET /` - Serve the page

When you open `http://localhost:8000`, the browser does a `GET /`. Flask looks for `index.html` inside the `templates/` folder and returns it.

#### Route `POST /speech-to-text` - Voice to text

```
Browser records audio --> POST /speech-to-text (raw bytes) --> worker.speech_to_text() --> JSON {"text": "what you said"}
```

- `request.data` gets the raw body (audio bytes).
- Builds a JSON response manually with `app.response_class`, setting status 200 (OK) and mimetype.

#### Route `POST /process-message` - The full flow

This is the most important route. It does **3 things in sequence**:

```
1. Receives user text
        |
2. Sends it to the LLM (Ollama) --> gets text response
        |
3. Converts response to audio (gTTS) --> encodes as base64
        |
4. Returns JSON with text + audio
```

- `request.json['userMessage']` - Flask automatically parses the JSON body.
- Cleans empty lines from the LLM response (LLMs sometimes generate extra line breaks).
- `base64.b64encode()` converts the binary MP3 bytes to ASCII text. This is necessary because JSON can only contain text, not binary data. The browser then decodes this to play the audio.
- Returns both: the text (to display on screen) and the audio (to play).

#### Startup (lines 65-66)

- `host='0.0.0.0'` listens on all network interfaces (not just localhost), useful for Docker.
- `port=8000` is the port number.

## Project structure

```
voice-assistant/
  server.py          # Flask backend (API routes)
  worker.py          # STT (Whisper), TTS (gTTS), LLM (Ollama/OpenAI)
  requirements.txt   # Python dependencies
  Dockerfile         # For running in Docker
  .env.example       # Configuration example
  .gitignore
  templates/
    index.html       # Frontend HTML
  static/
    script.js        # Frontend logic (recording, messages, UI)
    style.css        # Styles (light/dark mode)
```

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `LLM_BACKEND` | `ollama` | LLM provider: `ollama` or `openai` |
| `OLLAMA_MODEL` | `llama3` | Ollama model name |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama API URL |
| `OPENAI_API_KEY` | - | OpenAI API key (only if using OpenAI) |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model (only if using OpenAI) |

## License

Based on the [IBM Developer Skills Network lab](https://github.com/ibm-developer-skills-network/bkrva-chatapp-with-voice-and-openai-outline). Adapted for local execution.
