from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from rank_bm25 import BM25Okapi


@dataclass
class Page:
    document: str
    page: int  # 1-based, like a person reads it
    text: str


def load_pages(pdf_path: Path) -> list[Page]:
    reader = PdfReader(pdf_path)
    return [
        Page(document=pdf_path.stem, page=i + 1, text=p.extract_text() or "")
        for i, p in enumerate(reader.pages)
    ]


class Retriever:
    def __init__(self, pages: list[Page]):
        self.pages = pages
        self.index = BM25Okapi([p.text.lower().split() for p in pages])

    def search(self, question: str, k: int = 5) -> list[Page]:
        scores = self.index.get_scores(question.lower().split())
        ranked = sorted(zip(scores, self.pages), key=lambda x: x[0], reverse=True)
        return [page for _, page in ranked[:k]]