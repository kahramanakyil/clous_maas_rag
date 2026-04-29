import chromadb
from chromadb.config import Settings
import uuid
import json
import os

class VectorSearch:
    def __init__(self, embedder, persist_directory="chroma_data", registry_path="kb_registry.json"):
        self.client = chromadb.PersistentClient(
            path=persist_directory,
            settings=Settings(anonymized_telemetry=False)
        )
        self.embedder = embedder
        self.registry_path = registry_path
        self._init_registry()

    @property
    def collection(self):
        try:
            return self.client.get_or_create_collection(name="clous_knowledge")
        except ValueError:
            # If the database was manually deleted or corrupted on disk, recreate client
            self.client = chromadb.PersistentClient(
                path="chroma_data",
                settings=Settings(anonymized_telemetry=False)
            )
            return self.client.get_or_create_collection(name="clous_knowledge")

    def _init_registry(self):
        if not os.path.exists(self.registry_path):
            with open(self.registry_path, 'w') as f:
                json.dump({}, f)

    def _load_registry(self):
        with open(self.registry_path, 'r') as f:
            return json.load(f)

    def _save_registry(self, registry):
        with open(self.registry_path, 'w') as f:
            json.dump(registry, f, indent=2)

    def add_chunks(self, chunks, filename, is_temporary=False):
        """Embed and add chunks, track by filename."""
        texts = [c['text'] for c in chunks]
        embeddings = self.embedder.embed(texts)
        ids = [str(uuid.uuid4()) for _ in chunks]
        metadatas = [c['metadata'] for c in chunks]
        # Add filename to all metadatas
        for meta in metadatas:
            meta['filename'] = filename
            meta['is_temporary'] = is_temporary

        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas
        )

        # Update registry
        registry = self._load_registry()
        registry[filename] = {
            "chunks": len(chunks),
            "ids": ids,
            "is_temporary": is_temporary
        }
        self._save_registry(registry)

    def search(self, query, top_k=5, filter_temporary=None, filter_filename=None):
        query_emb = self.embedder.embed([query])[0]
        
        where = {}
        filters = []
        if filter_temporary is not None:
            filters.append({"is_temporary": filter_temporary})
        if filter_filename is not None:
            filters.append({"filename": filter_filename})
            
        if len(filters) > 1:
            where = {"$and": filters}
        elif len(filters) == 1:
            where = filters[0]
        else:
            where = None
            
        results = self.collection.query(
            query_embeddings=[query_emb], 
            n_results=top_k,
            where=where
        )
        retrieved = []
        for i in range(len(results['documents'][0])):
            retrieved.append({
                'text': results['documents'][0][i],
                'metadata': results['metadatas'][0][i],
                'distance': results['distances'][0][i]
            })
        return retrieved

    def list_files(self, include_temporary=False):
        """Return list of files in registry, filtering by temporary status."""
        registry = self._load_registry()
        if include_temporary:
            return registry
        return {k: v for k, v in registry.items() if not v.get('is_temporary', False)}

    def delete_file(self, filename):
        """Delete all chunks associated with a filename."""
        registry = self._load_registry()
        if filename not in registry:
            return False
        ids = registry[filename]['ids']
        self.collection.delete(ids=ids)
        del registry[filename]
        self._save_registry(registry)
        return True