from evals.checks import extract_numbers, number_matches
from evals.checks import citations_verified, has_citation, passage_on_page
from evals.checks import evidence_rank, grounded_elsewhere, hit_at_k, recall_at_k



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


PAGE = "(8) The shareholder proposal regarding a congruency report  was defeated:\nFor 19,718,780"


def test_passage_found_despite_spacing():
    assert passage_on_page("(8)The shareholder proposal regarding a congruency report was defeated", PAGE)


def test_passage_with_ellipsis_found():
    assert passage_on_page("The shareholder proposal ... was defeated", PAGE)


def test_made_up_passage_not_found():
    assert not passage_on_page("The shareholder proposal was approved", PAGE)


def test_not_found_answers_need_no_citation():
    assert has_citation("not found", []) is None


def test_real_answer_without_citation_fails():
    assert has_citation("Capex was $1,577 million.", []) is False


def test_citations_verified_uses_page_lookup():
    citations = [{"document": "DOC", "page": 4, "passage": "was defeated"}]
    assert citations_verified(citations, lambda doc, page: PAGE) is True

def test_curly_apostrophes_match_straight_ones():
    assert passage_on_page("3M's Board of Directors", "3M\u2019s Board of Directors declared")

def test_hit_and_rank():
    assert hit_at_k([129, 49, 60], [60]) is True
    assert evidence_rank([129, 49, 60], [60]) == 3


def test_recall_with_several_evidence_pages():
    assert recall_at_k([48, 61, 52], [48, 50, 52]) == 2 / 3


def test_miss_gives_no_rank():
    assert evidence_rank([1, 2, 3], [60]) is None


def test_grounded_elsewhere_when_page_missed_but_citations_verified():
    assert grounded_elsewhere([129, 49], [60], "Capex was $1,577 million.", True) is True


def test_not_grounded_when_answer_is_not_found():
    assert grounded_elsewhere([129, 49], [60], "not found", None) is False