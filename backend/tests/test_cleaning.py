from app.services.cleaning import clean_pages, clean_text


def test_joins_words_broken_across_lines():
    assert clean_text("machine learn-\ning is fun") == "machine learning is fun"


def test_keeps_real_hyphens_and_numbers():
    assert clean_text("k-means\n3-\n4") == "k-means\n3-\n4"


def test_keeps_mathematical_symbols():
    # NFKC normalisation would turn this into "x2 + yi", which is a different formula.
    assert clean_text("x² + yᵢ ≤ ∑ αⱼ") == "x² + yᵢ ≤ ∑ αⱼ"


def test_expands_ligatures_and_drops_invisible_characters():
    assert clean_text("the ﬁrst\u200b eﬀect\x07") == "the first effect"


def test_collapses_spaces_but_keeps_code_indentation():
    assert clean_text("a    b\n    return  x") == "a b\n    return x"


def test_removes_running_header_and_page_numbers():
    pages = [f"Course Notes 2026\nUnique text {i}\nmore\nPage {i} of 5" for i in range(1, 6)]
    cleaned, removed = clean_pages(pages, remove_running_lines=True)
    assert cleaned[2] == "Unique text 3\nmore"
    assert removed == 10


def test_keeps_headings_that_differ_only_by_number():
    pages = [f"Chapter {i}\nbody {i}\nend {i} x" for i in range(1, 6)]
    cleaned, removed = clean_pages(pages, remove_running_lines=True)
    assert cleaned[0].startswith("Chapter 1")
    assert removed == 0
