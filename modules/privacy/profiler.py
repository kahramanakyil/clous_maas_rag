from presidio_analyzer import AnalyzerEngine, PatternRecognizer, Pattern
from presidio_analyzer.nlp_engine import NlpEngineProvider

class SensitivityProfiler:
    def __init__(self):
        # Create NLP engine with spaCy for English
        provider = NlpEngineProvider(nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]
        })
        nlp_engine = provider.create_engine()
        self.analyzer = AnalyzerEngine(nlp_engine=nlp_engine)

        # List of entity types that we trust for ANY language
        self.trusted_entities = {
            "EMAIL_ADDRESS", "PHONE_NUMBER", "CREDIT_CARD",
            "IBAN_CODE", "IP_ADDRESS", "SALARY",
            "TR_ID_NUMBER", "PASSPORT_NUMBER", "DATE_OF_BIRTH"
        }

        # Add our custom, high‑precision recognizers
        self._add_custom_recognizers()

    def _add_custom_recognizers(self):
        # Email address
        email_pat = Pattern(name="email", regex=r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", score=0.95)
        self.analyzer.registry.add_recognizer(PatternRecognizer(supported_entity="EMAIL_ADDRESS", patterns=[email_pat]))

        # Turkish TC Kimlik No
        tc_pat = Pattern(name="tc_kimlik", regex=r"\b[1-9][0-9]{9}[02468]\b", score=0.9)
        self.analyzer.registry.add_recognizer(PatternRecognizer(supported_entity="TR_ID_NUMBER", patterns=[tc_pat]))

        # Turkish phone
        tr_phone_pat = Pattern(name="tr_phone", regex=r"\b0[5-7][0-9]{1}[-\s]?[0-9]{3}[-\s]?[0-9]{2}[-\s]?[0-9]{2}\b", score=0.85)
        self.analyzer.registry.add_recognizer(PatternRecognizer(supported_entity="PHONE_NUMBER", patterns=[tr_phone_pat]))

        # IBAN
        iban_pat = Pattern(name="iban", regex=r"\b[A-Z]{2}[0-9]{2}[A-Z0-9]{1,30}\b", score=0.75)
        self.analyzer.registry.add_recognizer(PatternRecognizer(supported_entity="IBAN_CODE", patterns=[iban_pat]))

        # Credit card
        cc_pat = Pattern(name="credit_card", regex=r"\b(?:\d[ -]*?){13,16}\b", score=0.6)
        self.analyzer.registry.add_recognizer(PatternRecognizer(supported_entity="CREDIT_CARD", patterns=[cc_pat]))

        # Salary amounts
        salary_pat = Pattern(name="salary_amount", regex=r"(?:€|USD|TL)\s?\d{1,3}(?:[.,]\d{3})*(?:\.\d+)?", score=0.7)
        self.analyzer.registry.add_recognizer(PatternRecognizer(supported_entity="SALARY", patterns=[salary_pat]))

        # Passport
        passport_pat = Pattern(name="passport", regex=r"\b[A-Z]{1,2}\d{6,9}\b", score=0.65)
        self.analyzer.registry.add_recognizer(PatternRecognizer(supported_entity="PASSPORT_NUMBER", patterns=[passport_pat]))

        # DOB
        dob_pat = Pattern(name="dob", regex=r"\b\d{1,2}[./-]\d{1,2}[./-]\d{4}\b", score=0.3)
        self.analyzer.registry.add_recognizer(PatternRecognizer(supported_entity="DATE_OF_BIRTH", patterns=[dob_pat]))

    def _is_turkish(self, text):
        """Simple heuristic: if the text contains Turkish‑specific characters."""
        tr_chars = set("çğıöşüÇĞİÖŞÜ")
        if not text:
            return False
        count = sum(1 for c in text if c in tr_chars)
        return (count / len(text)) > 0.005 if len(text) > 0 else False

    def profile(self, text, metadata=None):
        """Analyze text and return both the sensitivity score and the filtered results."""
        results = self.analyzer.analyze(text=text, language="en", score_threshold=0.5)

        general_whitelist = {
            'whatsapp', 'mp4', 'pdf', 'docx', 'video', 'file', 'image', 'photo', 'jpeg', 'jpg', 'png'
        }
        
        filtered_initial = []
        for r in results:
            entity_text = text[r.start:r.end].lower().strip()
            if entity_text in general_whitelist:
                continue
            filtered_initial.append(r)
        results = filtered_initial

        if self._is_turkish(text):
            # Whitelist for broad locations that are not PII in a corporate policy context
            geo_whitelist = {
                'almanya', 'germany', 'türkiye', 'turkey', 'istanbul', 'ankara', 'izmir', 
                'londra', 'london', 'paris', 'fransa', 'france', 'abd', 'usa', 'new york', 
                'dubai', 'singapur', 'singapore', 'çin', 'china', 'avrupa', 'amerika'
            }
            
            filtered = []
            for r in results:
                entity_text = text[r.start:r.end].lower().strip()
                if r.entity_type == "LOCATION" and entity_text in geo_whitelist:
                    continue # Do not mask whitelisted geographic terms
                
                if r.entity_type in self.trusted_entities:
                    filtered.append(r)
                elif r.score > 0.6:
                    if entity_text not in ['doküman kodu', 'revizyon', 'tarih', 'sayfa', 'ekler']:
                        filtered.append(r)
                elif hasattr(r, 'analysis_explanation'):
                    recognizer_name = getattr(r.analysis_explanation, 'recognizer_name', '')
                    if 'PatternRecognizer' in recognizer_name:
                        filtered.append(r)
            results = filtered

        critical_entities = {"EMAIL_ADDRESS", "PHONE_NUMBER", "TR_ID_NUMBER", "CREDIT_CARD", "IBAN_CODE"}
        has_critical = any(r.entity_type in critical_entities for r in results)

        if has_critical:
            score = 0.8
        else:
            type_weights = {
                "PERSON": 0.8, "ORGANIZATION": 0.7, "LOCATION": 0.5,
                "EMAIL_ADDRESS": 1.0, "PHONE_NUMBER": 0.9, "CREDIT_CARD": 1.0,
                "IBAN_CODE": 1.0, "SALARY": 0.8, "TR_ID_NUMBER": 1.0,
                "PASSPORT_NUMBER": 0.9, "DATE_OF_BIRTH": 0.8, "IP_ADDRESS": 0.7
            }
            tokens = text.split()
            density_score = min(len(results) / max(len(tokens), 1) * 5, 1.0)
            weighted_sum = sum(type_weights.get(r.entity_type, 0.4) * r.score for r in results)
            entity_score = min(weighted_sum / 2.0, 1.0) if results else 0
            
            meta_score = 0.0
            sensitive_keywords = ['confidential', 'salary', 'payroll', 'hr', 'ssn', 'passport', 'contract', 'nda', 'private', 'secret', 'tc kimlik', 'maaş', 'ücret', 'kimlik', 'sözleşme', 'politika', 'seyahat', 'masraf']
            if metadata:
                fname = str(metadata.get('filename', '')).lower()
                for kw in sensitive_keywords:
                    if kw in fname: meta_score += 0.3
                meta_score = min(meta_score, 0.6)

            score = min(0.3 * density_score + 0.5 * entity_score + 0.2 * meta_score, 1.0)
        
        return score, results

    def score(self, text, metadata=None):
        s, _ = self.profile(text, metadata)
        return s