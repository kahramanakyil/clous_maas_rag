from docx import Document
from pptx import Presentation
from openpyxl import load_workbook
from .chunker import Chunker

class OfficeParser:
    def __init__(self):
        self.chunker = Chunker()

    def parse(self, file_path):
        ext = file_path.split('.')[-1].lower()
        if ext == 'docx':
            doc = Document(file_path)
            full_text = "\n".join([p.text for p in doc.paragraphs])
            chunks = self.chunker.chunk_text(full_text)
            return [{'text': c, 'metadata': {'type': 'docx', 'chunk_index': i}} for i, c in enumerate(chunks)]
        elif ext == 'pptx':
            prs = Presentation(file_path)
            slides = []
            for i, slide in enumerate(prs.slides):
                slide_text = []
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        slide_text.append(shape.text)
                if slide_text:
                    slides.append({'text': "\n".join(slide_text), 
                                   'metadata': {'slide': i+1, 'type': 'pptx'}})
            return slides
        elif ext == 'xlsx':
            wb = load_workbook(file_path, data_only=True)
            sheets = []
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                rows = []
                for row in ws.iter_rows(values_only=True):
                    rows.append(" | ".join([str(cell) if cell is not None else "" for cell in row]))
                if rows:
                    sheets.append({'text': "\n".join(rows),
                                   'metadata': {'sheet': sheet_name, 'type': 'xlsx'}})
            return sheets