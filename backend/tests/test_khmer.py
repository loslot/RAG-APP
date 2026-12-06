from app.khmer import KHMER_STYLE, clean_khmer_answer, strip_foreign_scripts
from app.rag import build_messages


def test_removes_foreign_scripts_and_vietnamese_words():
    # Real gemma3:4b output: Korean + Vietnamese leaked into a Khmer word.
    raw = "សំខាន់សម្រាប់ប្រទេសកម្ព차 vìវាជាមូលដ្ឋាន"
    assert clean_khmer_answer(raw) == "សំខាន់សម្រាប់ប្រទេសកម្ព វាជាមូលដ្ឋាន"
    assert strip_foreign_scripts("ខ្មែរ中文ไทย") == "ខ្មែរ"


def test_keeps_english_terms_and_numbers():
    text = "RAG (Retrieval-Augmented Generation) ប្រើ Python 3.12 និង ៩.៥ តោន [1]។"
    assert clean_khmer_answer(text) == text


def test_fixes_khmer_punctuation():
    assert clean_khmer_answer("វាល្អ [1]. វាលឿន.") == "វាល្អ [1]។ វាលឿន។"
    assert clean_khmer_answer("ដូចខាងក្រោម:\n- មួយ ។") == "ដូចខាងក្រោម៖\n- មួយ។"
    assert clean_khmer_answer("ចប់។។") == "ចប់។"


def test_code_is_not_touched():
    text = "ឧទាហរណ៍៖\n```python\nprint('vì 차.')\nx = 1.\n```\nនិង `a:` ផង។"
    assert clean_khmer_answer(text) == text


def test_khmer_style_only_for_khmer_answers():
    system_km, _ = build_messages("តើ RAG ជាអ្វី?", [], [], "km")
    system_en, _ = build_messages("What is RAG?", [], [], "en")
    assert KHMER_STYLE in system_km
    assert KHMER_STYLE not in system_en
