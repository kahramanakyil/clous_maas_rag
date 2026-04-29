import os
import tempfile
import whisper
import traceback
import subprocess
from moviepy import VideoFileClip
import imageio_ffmpeg
import easyocr
import cv2
import numpy as np
from PIL import Image

# Inject the ffmpeg binary from imageio-ffmpeg into the system environment
try:
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    ffmpeg_dir = os.path.dirname(ffmpeg_exe)
    
    # Whisper looks for "ffmpeg" specifically. 
    # imageio-ffmpeg often names the binary "ffmpeg-win64-v4.2.2.exe"
    # We create a copy named "ffmpeg.exe" so the 'ffmpeg' command works.
    standard_ffmpeg = os.path.join(ffmpeg_dir, "ffmpeg.exe")
    if not os.path.exists(standard_ffmpeg):
        import shutil
        try:
            shutil.copy2(ffmpeg_exe, standard_ffmpeg)
            print(f"Created ffmpeg alias: {standard_ffmpeg}")
        except Exception as e:
            print(f"Failed to create ffmpeg alias (might need admin, or already exists): {e}")

    os.environ["IMAGEIO_FFMPEG_EXE"] = ffmpeg_exe
    os.environ["FFMPEG_BINARY"] = standard_ffmpeg
    os.environ["FFMPEG_EXECUTABLE"] = standard_ffmpeg
    
    if ffmpeg_dir not in os.environ["PATH"]:
        os.environ["PATH"] = ffmpeg_dir + os.pathsep + os.environ["PATH"]

    print(f"--- FFMPEG SYSTEM TEST ---")
    # Test using the generic "ffmpeg" command name
    res = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True)
    if res.returncode == 0:
        print("FFmpeg Generic Command: SUCCESS")
    else:
        print(f"FFmpeg Generic Command: FAILED (using alias {standard_ffmpeg})")
    print(f"--------------------------")
except Exception as e:
    print(f"FFmpeg Setup Error: {e}")

class VideoParser:
    def __init__(self, model_size="tiny"): # Using 'tiny' for maximum speed on CPU
        # Set device to cpu explicitly to avoid warnings, and we'll handle fp16 in transcribe
        try:
            print(f"Initializing High-Speed Video Intelligence (Model: {model_size})...")
            self.whisper_model = whisper.load_model(model_size, device="cpu")
            self.ocr_reader = easyocr.Reader(['en', 'tr'], verbose=False)
        except Exception:
            traceback.print_exc()

    def parse(self, file_path, progress_callback=None, should_stop=None):
        if not os.path.exists(file_path):
            return [{"text": f"Error: File not found at {file_path}", "metadata": {"error": True}}]

        clips_chunks = []
        # Extract audio and transcribe
        try:
            if progress_callback: progress_callback(32, "Step 1/2: High-Speed Transcription (Tiny)...")
            print(f"Step 1/2: Extracting and Transcribing Audio...")
            with VideoFileClip(file_path) as video:
                audio = video.audio
                if audio is not None:
                    try:
                        # Use a stable temp path for Windows
                        tmp_audio_path = os.path.join(tempfile.gettempdir(), f"temp_audio_{os.getpid()}.wav")
                        audio.write_audiofile(tmp_audio_path, logger=None)
                        
                        audio_chunks = self._transcribe_audio(tmp_audio_path)
                        clips_chunks.extend(audio_chunks)
                        
                        if os.path.exists(tmp_audio_path):
                            try:
                                os.remove(tmp_audio_path)
                            except: pass
                    except Exception as e:
                        print(f"Audio transcription failed (video might be silent): {e}")
                        if progress_callback: progress_callback(38, "Audio is silent/unreadable, skipping to visuals...")
            
            if progress_callback: progress_callback(40, "Step 2/2: Fast Visual Scan (OCR)...")
            print(f"Step 2/2: Performing Visual Analysis (OCR)...")
            # Re-open the video to ensure the reader is fresh for frame extraction
            try:
                with VideoFileClip(file_path) as video_ocr:
                    duration = video_ocr.duration
                    # Increase interval to 60s for faster processing, and cap at 10 frames
                    interval = 60 if duration > 120 else 30
                    num_frames = min(int(duration / interval), 10)
                    if num_frames == 0: num_frames = 1
                    # Sample frames more sparsely
                    for i in range(num_frames):
                        t = i * (duration / num_frames)
                        if should_stop and should_stop():
                            print("Task cancelled by user during OCR loop.")
                            raise InterruptedError("Task cancelled by user.")
                            
                        prog = 40 + int((i/num_frames) * 10) 
                        msg = f"Scanning Visuals: {int((i/num_frames)*100)}% complete..."
                        print(f"  > {msg}")
                        if progress_callback: progress_callback(prog, msg)
                        
                        frame = video_ocr.get_frame(t)
                        pil_img = Image.fromarray(frame)
                        ocr_text = self._ocr_frame(np.array(pil_img))
                        if ocr_text.strip():
                            clips_chunks.append({
                                "text": ocr_text,
                                "metadata": {
                                    "start": t,
                                    "end": t+interval,
                                    "type": "video_frame"
                                }
                            })
            except Exception:
                print("Visual analysis (OCR) skipped or failed, but audio transcription is preserved.")
                traceback.print_exc()

        except Exception:
            print(f"Video parsing failed for {file_path}")
            traceback.print_exc()
            
        # Final safety: if no text was found (silent + no text on screen), add a placeholder
        if not clips_chunks:
            clips_chunks.append({
                "text": f"Video file {os.path.basename(file_path)} was processed but no speech or on-screen text was detected.",
                "metadata": {"type": "placeholder", "empty": True}
            })

        return clips_chunks

    def _transcribe_audio(self, audio_path):
        # fp16=False is required for CPU processing
        result = self.whisper_model.transcribe(audio_path, fp16=False)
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
                        "type": "audio_from_video"
                    }
                })
        return chunks

    def _ocr_frame(self, frame_np):
        # Convert to RGB if needed
        if len(frame_np.shape) == 3 and frame_np.shape[2] == 3:
            pass
        results = self.ocr_reader.readtext(frame_np, detail=0)
        return " ".join(results)