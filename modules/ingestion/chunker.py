import re

class Chunker:
    def __init__(self, chunk_size=1500, chunk_overlap=200):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_text(self, text):
        """
        Splits text into chunks of roughly chunk_size with chunk_overlap.
        Tries to split at paragraph or sentence boundaries.
        """
        # Clean up double newlines
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        # Split by paragraphs first
        paragraphs = text.split('\n\n')
        chunks = []
        current_chunk = ""

        for p in paragraphs:
            if len(current_chunk) + len(p) <= self.chunk_size:
                current_chunk += p + "\n\n"
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                
                # If paragraph itself is too large, split by sentences
                if len(p) > self.chunk_size:
                    sentences = re.split(r'(?<=[.!?]) +', p)
                    for s in sentences:
                        if len(current_chunk) + len(s) <= self.chunk_size:
                            current_chunk += s + " "
                        else:
                            if current_chunk:
                                chunks.append(current_chunk.strip())
                            current_chunk = s + " "
                else:
                    current_chunk = p + "\n\n"
        
        if current_chunk:
            chunks.append(current_chunk.strip())

        return chunks
