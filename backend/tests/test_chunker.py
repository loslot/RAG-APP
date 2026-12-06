from app.chunker import RecursiveCharacterSplitter, chunk_document
from app.loaders.base import LoadedDocument, Page

KHMER_SENTENCE = "ប្រទេសកម្ពុជាស្ថិតនៅក្នុងតំបន់អាស៊ីអាគ្នេយ៍។"  # no spaces at all


def test_chunks_never_exceed_size():
    text = (KHMER_SENTENCE * 60 + "\n\n") * 3
    splitter = RecursiveCharacterSplitter(chunk_size=200, chunk_overlap=40)
    chunks = splitter.split_text(text)
    assert len(chunks) > 3
    assert all(len(c) <= 200 for c in chunks)


def test_khmer_splits_on_khmer_full_stop():
    splitter = RecursiveCharacterSplitter(chunk_size=100, chunk_overlap=0)
    for chunk in splitter.split_text(KHMER_SENTENCE * 10):
        assert chunk.endswith("។")  # cut at sentence ends, never mid-word


def test_overlap_repeats_text():
    splitter = RecursiveCharacterSplitter(chunk_size=100, chunk_overlap=50)
    chunks = splitter.split_text(KHMER_SENTENCE * 10)
    assert chunks[1].startswith(KHMER_SENTENCE)  # last sentence of chunk 0 repeated
    assert chunks[0].endswith(KHMER_SENTENCE)


def test_no_text_lost_without_overlap():
    text = "Hello world. " * 50 + "\n\n" + KHMER_SENTENCE * 20
    splitter = RecursiveCharacterSplitter(chunk_size=120, chunk_overlap=0)
    joined = "".join(splitter.split_text(text))
    assert joined.replace(" ", "").replace("\n", "") == text.replace(" ", "").replace("\n", "")


def test_metadata_per_page():
    doc = LoadedDocument("a.pdf", "pdf", [Page("one", 1), Page("two", 2, label="slide 2")])
    chunks = chunk_document(doc, RecursiveCharacterSplitter(), doc_id="d1", upload_date="x")
    assert [c.metadata["page"] for c in chunks] == [1, 2]
    assert [c.metadata["chunk_index"] for c in chunks] == [0, 1]
    assert chunks[1].metadata["location"] == "slide 2"
    assert set(chunks[0].metadata) >= {"file_name", "file_type", "page", "chunk_index", "upload_date"}
