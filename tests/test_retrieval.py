from docqa.retrieval import Page, Retriever

PAGES = [
    Page("doc", 1, "Revenue grew in Europe and Asia during the year."),
    Page("doc", 2, "Purchases of property, plant and equipment were 1,577 million."),
    Page("doc", 3, "The board of directors met four times."),
]


def test_search_ranks_matching_page_first():
    top = Retriever(PAGES).search("purchases of property plant and equipment", k=1)
    assert top[0].page == 2


def test_search_returns_k_pages():
    assert len(Retriever(PAGES).search("revenue", k=2)) == 2