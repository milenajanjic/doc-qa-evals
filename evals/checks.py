import re
import unicodedata

# A number that isn't part of a word or another number: skips "3M" and "MMM26", keeps "$1,577" and "8.7"
NUMBER = re.compile(r"(?<![A-Za-z\d.])-?\d+(?:\.\d+)?(?![A-Za-z\d])")


def extract_numbers(text: str) -> list[float]:
    """Find standalone numbers, ignoring $, commas and % signs: '$1,577 million' -> [1577.0]."""
    return [float(n) for n in NUMBER.findall(text.replace(",", ""))]


def number_matches(
    answer: str, expected: str, question_type: str, tolerance: float = 0.01
) -> bool | None:
    """True/False for numeric-answer questions; None when the answer isn't a single number."""
    if question_type != "metrics-generated":
        return None  # judgment and descriptive questions: left to the judge
    expected_numbers = extract_numbers(expected)
    if not expected_numbers:
        return None
    target = expected_numbers[0]
    return any(abs(n - target) <= abs(target) * tolerance for n in extract_numbers(answer))
    
# Typographic characters in PDFs vs plain ones the model writes
PUNCTUATION = str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"',
                             "\u2013": "-", "\u2014": "-"})


def normalize(text: str) -> str:
    """Lowercase, unify typographic punctuation, and remove all whitespace."""
    text = unicodedata.normalize("NFKC", text).translate(PUNCTUATION)
    return re.sub(r"\s+", "", text).lower()


def passage_on_page(passage: str, page_text: str) -> bool:
    """True if the quoted passage (or every part of it around '...') appears on the page."""
    parts = [p for p in re.split(r"\.\.\.|…", passage) if p.strip()]
    page = normalize(page_text)
    return bool(parts) and all(normalize(p) in page for p in parts)


def has_citation(answer: str, citations: list[dict]) -> bool | None:
    """Real answers must cite something; 'not found' answers are exempt (None)."""
    if answer.strip().lower().startswith("not found"):
        return None
    return len(citations) > 0


def citations_verified(citations: list[dict], get_page_text) -> bool | None:
    """True if every citation's passage is really on its cited page; None if there are no citations."""
    if not citations:
        return None
    return all(
        passage_on_page(c["passage"], get_page_text(c["document"], c["page"])) for c in citations
    )
def hit_at_k(retrieved: list[int], evidence: list[int]) -> bool:
    """True if any official evidence page was retrieved."""
    return any(p in retrieved for p in evidence)


def recall_at_k(retrieved: list[int], evidence: list[int]) -> float:
    """Share of official evidence pages that were retrieved (0.0 to 1.0)."""
    if not evidence:
        return 0.0
    return sum(p in retrieved for p in evidence) / len(evidence)


def evidence_rank(retrieved: list[int], evidence: list[int]) -> int | None:
    """Position (1-based) of the first official evidence page, or None if none was retrieved."""
    for position, page in enumerate(retrieved, start=1):
        if page in evidence:
            return position
    return None


def grounded_elsewhere(
    retrieved: list[int], evidence: list[int], answer: str, citations_ok: bool | None
) -> bool:
    """Official page missed, but the answer cites verified passages from other pages."""
    answered = not answer.strip().lower().startswith("not found")
    return not hit_at_k(retrieved, evidence) and answered and citations_ok is True