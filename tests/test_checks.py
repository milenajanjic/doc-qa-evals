from evals.checks import extract_numbers, number_matches


def test_same_number_different_format():
    assert number_matches("3M's capex was $1,577 million.", "$1577.00", "metrics-generated") is True


def test_rounding_within_tolerance():
    assert number_matches("USD 8.7 billion", "$8.70", "metrics-generated") is True


def test_wrong_number_fails():
    assert number_matches("Capex was $1,373 million.", "$1577.00", "metrics-generated") is False


def test_digits_inside_names_are_ignored():
    assert extract_numbers("3M's 1.500% Notes (MMM26)") == [1.5]


def test_judgment_questions_are_not_checked():
    # The 5.1% in the expected answer is evidence, not the answer: the judge decides
    assert number_matches("Capex was 5.1% of sales.", "No. CAPEX/Revenue: 5.1%", "domain-relevant") is None