import spacy

class EntityExtractor:
    def __init__(self, model="en_core_web_sm"):
        self.nlp = spacy.load(model)

    def extract(self, text):
        doc = self.nlp(text)
        entities = []
        for ent in doc.ents:
            entities.append({"name": ent.text, "type": ent.label_})
        return entities