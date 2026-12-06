import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from rank_bm25 import BM25Okapi

# Analyst terms → the accounting wording reports typically use (general finance vocabulary)
SYNONYMS = {
    "capital expenditure": "purchases of property plant and equipment capital spending",
    "capex": "purchases of property plant and equipment capital expenditures",
    "ppne": "property plant and equipment net",
    "pp&e": "property plant and equipment net",
    "d&a": "depreciation and amortization",
    "quick ratio": "cash and cash equivalents accounts receivable total current liabilities",
    "current ratio": "total current assets total current liabilities",
    "operating margin": "operating income net sales revenue",
    "revenue": "net sales total revenue",
    "cash flow statement": "consolidated statements of cash flows investing activities operating activities",
    "statement of cash flows": "consolidated statements of cash flows investing activities operating activities",
    "balance sheet": "consolidated balance sheets total assets total liabilities equity",
    "income statement": "consolidated statements of income net sales operating income",
    "p&l": "consolidated statements of income net sales operating income",
}


@dataclass
class Page:
    document: str
    page: int  # 1-based, like a person reads it
    text: str


def tokenize(text: str) -> list[str]:
    """Lowercase words and numbers without punctuation: 'Statement.' -> 'statement', '1,577' -> '1577'."""
    return re.findall(r"[a-z0-9]+", text.lower().replace(",", ""))


def expand_query(question: str) -> str:
    """Add accounting wording for analyst terms found in the question."""
    lowered = question.lower()
    extra = [words for term, words in SYNONYMS.items() if term in lowered]
    return question + " " + " ".join(extra)


def load_pages(pdf_path: Path) -> list[Page]:
    reader = PdfReader(pdf_path)
    return [
        Page(document=pdf_path.stem, page=i + 1, text=p.extract_text() or "")
        for i, p in enumerate(reader.pages)
    ]


class Retriever:
    def __init__(self, pages: list[Page], clean_tokens: bool = False, expand: bool = True):
        self.pages = pages
        self.clean_tokens = clean_tokens
        self.expand = expand
        self.index = BM25Okapi([self._words(p.text) for p in pages])

    def _words(self, text: str) -> list[str]:
        return tokenize(text) if self.clean_tokens else text.lower().split()

    def search(self, question: str, k: int = 5) -> list[Page]:
        query = expand_query(question) if self.expand else question
        scores = self.index.get_scores(self._words(query))
        ranked = sorted(zip(scores, self.pages), key=lambda x: x[0], reverse=True)
        return [page for _, page in ranked[:k]]