import fitz  # pymupdf
from .chunker import Chunker

class PdfParser:
    def __init__(self):
        self.chunker = Chunker()

    def parse(self, file_path):
        doc = fitz.open(file_path)
        all_chunks = []
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text()
            if text.strip():
                page_chunks = self.chunker.chunk_text(text)
                for i, c in enumerate(page_chunks):
                    all_chunks.append({
                        'text': c,
                        'metadata': {'page': page_num + 1, 'type': 'pdf', 'chunk_index': i}
                    })
        doc.close()
        return all_chunks