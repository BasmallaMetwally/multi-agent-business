from tools.rag_tool import ReportIndex, ReportSearchTool, chunk_text


def test_chunk_text_respects_size():
    text = "word " * 500
    chunks = chunk_text(text, chunk_size=100, overlap=20)
    assert len(chunks) > 1
    assert all(len(c) <= 100 for c in chunks)


def test_chunk_text_overlap_shares_content():
    text = "abcdefghij" * 20
    chunks = chunk_text(text, chunk_size=50, overlap=10)
    # consecutive chunks should share the overlap region
    assert chunks[0][-10:] == chunks[1][:10]


def test_chunk_text_empty_input():
    assert chunk_text("") == []
    assert chunk_text("   ") == []


def test_report_index_retrieves_relevant_chunk():
    chunks = [
        "The quarterly revenue grew because of strong online sales this year.",
        "The office cafeteria menu changed to include more vegetarian options.",
        "Marketing spend on paid social increased margin pressure this quarter.",
    ]
    idx = ReportIndex(chunks)
    hits = idx.search("revenue growth online sales", k=1)
    assert hits and "revenue" in hits[0]


def test_report_index_empty():
    idx = ReportIndex([])
    assert idx.is_empty
    assert idx.search("anything") == []


def test_report_search_tool_handles_empty_index():
    tool = ReportSearchTool(ReportIndex([]))
    assert "No report was uploaded" in tool.run(query="anything")


def test_report_search_tool_returns_excerpts():
    idx = ReportIndex(["Margin compression is the primary financial risk this quarter."])
    tool = ReportSearchTool(idx)
    result = tool.run(query="financial risk")
    assert "Margin compression" in result
