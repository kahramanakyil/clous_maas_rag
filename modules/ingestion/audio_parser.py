import os
import whisper
import tempfile

class AudioParser:
    def __init__(self, model_size="tiny"):
        self.model = whisper.load_model(model_size)

    def parse(self, file_path, progress_callback=None, should_stop=None):
        if should_stop and should_stop():
            raise InterruptedError("Task cancelled by user.")
            
        if progress_callback: progress_callback(35, "Transcribing Audio (Whisper)...")
        # Transcribe with word timestamps
        result = self.model.transcribe(file_path, word_timestamps=True, language=None, fp16=False)
        segments = result.get("segments", [])
        chunks = []
        for seg in segments:
            text = seg["text"].strip()
            if text:
                chunks.append({
                    "text": text,
                    "metadata": {
                        "start": seg["start"],
                        "end": seg["end"],
                        "type": "audio"
                    }
                })
        return chunks