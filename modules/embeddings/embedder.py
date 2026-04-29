import os
from sentence_transformers import SentenceTransformer
import numpy as np

# Set environment variables for better network resilience
os.environ["HTTP_TIMEOUT"] = "60"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

class Embedder:
    def __init__(self, model_name="BAAI/bge-m3"):
        try:
            # First attempt: load only from local cache (fast & offline)
            print(f"Attempting to load {model_name} from local cache...")
            self.model = SentenceTransformer(model_name, local_files_only=True)
            print("Loaded model from local cache.")
        except Exception:
            # Second attempt: try to download if missing
            print(f"Model not found locally or network check needed. Connecting to HuggingFace...")
            self.model = SentenceTransformer(model_name)
        
        self.dimension = self.model.get_sentence_embedding_dimension()

    def embed(self, texts):
        """Generate normalized embeddings."""
        embeddings = self.model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()  # Chroma expects list of floats