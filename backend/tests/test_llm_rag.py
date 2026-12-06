from app.llm import ThinkFilter, strip_think
from app.rag import Source, detect_language, is_idk, select_cited


def test_strip_think():
    assert strip_think("<think>a\nb</think>\n\nHello") == "Hello"
    assert strip_think("Hello<think>unfinished") == "Hello"


def test_think_filter_split_tags():
    f = ThinkFilter()
    pieces = ["<thi", "nk>secret", " stuff</th", "ink>\n\nHel", "lo <", "b>"]
    out = "".join(f.feed(p) for p in pieces) + f.flush()
    assert out == "Hello <b>"


def test_detect_language():
    assert detect_language("តើរាជធានីកម្ពុជាគឺអ្វី?") == "km"
    assert detect_language("What is the capital?") == "en"
    assert detect_language("តើ RAG ជាអ្វី?") == "km"


def _src(n, loc="page 1", doc="d"):
    return Source(n, doc, "f.pdf", 1, loc, -1, 0.9, "")


def test_select_cited():
    sources = [_src(1, "page 1"), _src(2, "page 2"), _src(3, "page 1")]
    assert [s.n for s in select_cited("A [2].", sources)] == [2]
    assert [s.n for s in select_cited("No citations", sources)] == [1, 2]  # deduped page 1
    assert select_cited("I don't know based on your documents.", sources) == []
    assert is_idk("ខ្ញុំមិនដឹងទេ ដោយផ្អែកលើឯកសាររបស់អ្នក។")


def test_select_cited_ignores_brackets_in_code():
    sources = [_src(1, "page 1"), _src(2, "page 2")]
    answer = "Use this [2]:\n```python\nx = arr[1]\n```\nand `y[1]` too."
    assert [s.n for s in select_cited(answer, sources)] == [2]
    # Unclosed block while streaming: still treated as code.
    assert [s.n for s in select_cited("See [1]\n```js\nlet a = b[2]", sources)] == [1]


def test_code_hint_only_when_context_has_code():
    from app.rag import build_messages, code_language, looks_like_code
    from app.vectorstore import SearchHit

    code = 'def fun(): #Defining a function\n\n   print("Welcome to Cambodia")\n\nfun() #Calling a function'
    prose = (
        "Python functions are reusable blocks of code used to perform a specific task.\n"
        "If you want to learn more:\nIntroduction (Part 1)\nSummary (Part 2)"
    )
    assert looks_like_code(code) and code_language(code, "2. Python.pdf") == "python"
    assert not looks_like_code(prose)
    assert not looks_like_code("ឯកសារនេះនិយាយអំពី Python។\nThe print() function is used for output.")

    hit = lambda text: SearchHit("id", text, {"file_name": "a.pdf", "location": "page 1"}, 0.9)
    _, with_code = build_messages("What is a function?", [hit(prose), hit(code)], [], "en")
    _, without = build_messages("What is a function?", [hit(prose)], [], "en")
    assert "```python" in with_code[-1]["content"]
    assert "contains code" not in without[-1]["content"]


def test_answer_language_choice():
    from app.rag import choose_language

    # Explicit request wins, and is removed from the text we search with.
    assert choose_language("What it function python?  answer in Khmer") == ("What it function python?", "km")
    assert choose_language("តើ function ជាអ្វី? ឆ្លើយជាភាសាអង់គ្លេស") == ("តើ function ជាអ្វី?", "en")
    assert choose_language("What is a list? reply in English", "km")[1] == "en"
    # Not a request: "Khmer" in the middle of a question.
    assert choose_language("What happened in Khmer Rouge times?") == ("What happened in Khmer Rouge times?", "en")
    # The user's setting, then the question's own language.
    assert choose_language("What is a list?", "km")[1] == "km"
    assert choose_language("តើ list ជាអ្វី?", "en")[1] == "en"
    assert choose_language("តើ list ជាអ្វី?")[1] == "km"

