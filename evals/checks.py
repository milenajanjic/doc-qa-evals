import re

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