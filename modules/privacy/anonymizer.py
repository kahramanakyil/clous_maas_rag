
import uuid
import sqlite3
import json
import os
import hashlib
import re
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig, EngineResult

class Anonymizer:
    def __init__(self, db_path="mappings.db"):
        self.engine = AnonymizerEngine()
        self.db_path = os.path.abspath(db_path)
        self._init_db()
        self.last_sample = {"original": "", "anon": ""}

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS mappings
                     (placeholder TEXT PRIMARY KEY, original TEXT, entity_type TEXT, role_required TEXT DEFAULT 'admin')''')
        # Index for faster reverse lookup
        c.execute('''CREATE INDEX IF NOT EXISTS idx_original ON mappings(original)''')
        conn.commit()
        conn.close()

    def _get_stable_id(self, text):
        """Generate a stable 6-char hex ID for a given string."""
        return hashlib.md5(text.encode('utf-8')).hexdigest()[:6].upper()

    def anonymize(self, original_text, analyzer_results):
        """
        Replace sensitive entities with stable placeholders.
        """
        anonymized = original_text
        # Sort results by start descending to avoid index shifts
        sorted_results = sorted(analyzer_results, key=lambda x: x.start, reverse=True)
        
        for res in sorted_results:
            etype = res.entity_type
            start = res.start
            end = res.end
            original_value = original_text[start:end]
            
            # Check if we already have a placeholder for this value
            stable_id = self._get_stable_id(original_value)
            placeholder = f"[{etype}_{stable_id}]"
            
            anonymized = anonymized[:start] + placeholder + anonymized[end:]
            self._store_mapping(placeholder, original_value, etype)

        if original_text.strip():
            self.last_sample = {"original": original_text, "anon": anonymized}

        return anonymized

    def _store_mapping(self, placeholder, original_value, entity_type):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("INSERT OR IGNORE INTO mappings (placeholder, original, entity_type) VALUES (?,?,?)",
                  (placeholder, original_value, entity_type))
        conn.commit()
        conn.close()

    def get_all_mappings(self, limit=50):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("SELECT placeholder, original, entity_type FROM mappings ORDER BY ROWID DESC LIMIT ?", (limit,))
        rows = c.fetchall()
        conn.close()
        return [{"placeholder": r[0], "original": r[1], "type": r[2]} for r in rows]

    def get_stats(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("SELECT COUNT(*), COUNT(DISTINCT entity_type) FROM mappings")
        count, unique_types = c.fetchone()
        
        c.execute("SELECT entity_type, COUNT(*) FROM mappings GROUP BY entity_type")
        types_breakdown = dict(c.fetchall())
        
        conn.close()
        return {
            "total_entities": count or 0,
            "unique_types": unique_types or 0,
            "types_breakdown": types_breakdown
        }

    def deanonymize(self, text, user_role="user"):
        """
        Replace placeholders back to original values if authorized.
        """
        if not text:
            return text

        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        
        # Find all potential placeholders
        matches = list(set(re.findall(r"\[[A-Z_]+_[A-Z0-9]+\]", text)))
        
        for placeholder in matches:
            c.execute("SELECT original, entity_type, role_required FROM mappings WHERE placeholder=?", (placeholder,))
            row = c.fetchone()
            if row:
                original, etype, required_role = row
                if required_role == "admin" and user_role != "admin":
                    replacement = f"[{etype}_REDACTED]"
                else:
                    replacement = original
                # Use string replace for whole placeholders
                text = text.replace(placeholder, replacement)
        
        conn.close()
        return text