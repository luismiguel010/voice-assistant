import os
import tempfile
import whisper
from gtts import gTTS
import requests

# Load Whisper model once at startup (using "base" for speed; use "small" or "medium" for better accuracy)
whisper_model = whisper.load_model("base")

# Determine LLM backend: "openai" or "ollama"
LLM_BACKEND = os.environ.get("LLM_BACKEND", "ollama")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3")
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")

# OpenAI client (only used if LLM_BACKEND == "openai")
openai_client = None
if LLM_BACKEND == "openai":
    from openai import OpenAI
    openai_client = OpenAI()


def speech_to_text(audio_binary):
    """Convert speech audio to text using local Whisper model."""
    # Write audio to a temporary file for Whisper to process
    with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
        tmp.write(audio_binary)
        tmp_path = tmp.name

    try:
        result = whisper_model.transcribe(tmp_path)
        text = result.get("text", "").strip()
        print("Whisper recognised text:", text)
        return text if text else "null"
    except Exception as e:
        print("Speech-to-text error:", e)
        return "null"
    finally:
        os.unlink(tmp_path)


def text_to_speech(text, voice=""):
    """Convert text to speech audio using gTTS. Returns WAV-like audio bytes."""
    try:
        # Map voice option to language (gTTS uses language codes, not named voices)
        lang = "en"
        if voice and "French" in voice:
            lang = "fr"
        elif voice and "Italian" in voice:
            lang = "it"

        tts = gTTS(text=text, lang=lang)
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            tts.save(tmp.name)
            tmp_path = tmp.name

        with open(tmp_path, "rb") as f:
            audio_data = f.read()

        os.unlink(tmp_path)
        print("text-to-speech: generated audio,", len(audio_data), "bytes")
        return audio_data
    except Exception as e:
        print("Text-to-speech error:", e)
        return b""


def openai_process_message(user_message):
    """Process user message through LLM (OpenAI or Ollama)."""
    prompt = "Act like a personal assistant. You can respond to questions, translate sentences, summarize news, and give recommendations. Keep responses concise - 2 to 3 sentences maximum."

    if LLM_BACKEND == "openai" and openai_client:
        openai_response = openai_client.chat.completions.create(
            model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": user_message},
            ],
            max_tokens=1000,
        )
        print("OpenAI response:", openai_response)
        return openai_response.choices[0].message.content

    else:
        # Use Ollama local model
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": user_message},
                ],
                "stream": False,
            },
        )
        response_json = response.json()
        print("Ollama response:", response_json)
        return response_json.get("message", {}).get("content", "Sorry, I couldn't process that.")
