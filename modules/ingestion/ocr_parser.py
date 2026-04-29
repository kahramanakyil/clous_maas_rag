import easyocr

class OcrParser:
    def __init__(self):
        self.reader = easyocr.Reader(['en', 'tr'])  # multilingual

    def parse(self, file_path):
        results = self.reader.readtext(file_path, detail=0)
        text = " ".join(results)
        return [{'text': text, 'metadata': {'type': 'image'}}]