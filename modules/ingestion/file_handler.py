import os
from werkzeug.utils import secure_filename
from .pdf_parser import PdfParser
from .office_parser import OfficeParser
from .ocr_parser import OcrParser
from .audio_parser import AudioParser
from .video_parser import VideoParser

# Instantiate heavy parsers once to avoid reloading models on every upload
audio_parser = AudioParser()
video_parser = VideoParser()

def process_file(file_path, original_filename=None, progress_callback=None, should_stop=None):
    """
    Process a file from a given path.
    Args:
        file_path: path to the temporary saved file
        original_filename: original uploaded filename (used for metadata)
        progress_callback: function(percent, message) to update progress
    """
    if progress_callback:
        progress_callback(31, f"Initializing parser for {original_filename or os.path.basename(file_path)}...")

    if original_filename:
        filename = secure_filename(original_filename)
    else:
        filename = secure_filename(os.path.basename(file_path))

    ext = os.path.splitext(filename)[1].lower()

    # Choose parser based on extension
    if ext == '.pdf':
        parser = PdfParser()
        chunks = parser.parse(file_path)
    elif ext in ['.docx', '.pptx', '.xlsx']:
        parser = OfficeParser()
        chunks = parser.parse(file_path)
    elif ext in ['.png', '.jpg', '.jpeg']:
        parser = OcrParser()
        chunks = parser.parse(file_path)
    elif ext in ['.mp3', '.wav', '.m4a', '.ogg']:
        chunks = audio_parser.parse(file_path, progress_callback=progress_callback, should_stop=should_stop)
    elif ext in ['.mp4', '.mov', '.avi', '.mkv']:
        chunks = video_parser.parse(file_path, progress_callback=progress_callback, should_stop=should_stop)
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    # Enrich metadata with filename for each chunk
    for chunk in chunks:
        if 'metadata' not in chunk:
            chunk['metadata'] = {}
        chunk['metadata']['filename'] = filename
        chunk['metadata']['source'] = filename

    return {
        "filename": filename,
        "chunks": chunks
    }