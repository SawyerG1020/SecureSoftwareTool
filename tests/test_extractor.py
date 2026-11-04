import pytest
from root.extractor import (
    read_pdf,
    load_documents,
    build_zero_shot_prompt,
    build_few_shot_prompt,
    build_chain_of_thought_prompt,
    extract_kdes,
    save_llm_outputs,
)


def test_read_pdf_rejects_bad_input(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_pdf(str(tmp_path / "missing.pdf"))

    txt = tmp_path / "a.txt"
    txt.write_text("hello")
    with pytest.raises(ValueError):
        read_pdf(str(txt))


def test_build_zero_shot_prompt():
    prompt = build_zero_shot_prompt("SAMPLE TEXT")
    assert isinstance(prompt, str)
    assert "SAMPLE TEXT" in prompt
    assert "YAML" in prompt


def test_build_few_shot_prompt():
    prompt = build_few_shot_prompt("SAMPLE TEXT")
    assert isinstance(prompt, str)
    assert "SAMPLE TEXT" in prompt
    assert "EXAMPLE OUTPUT" in prompt


def test_build_chain_of_thought_prompt():
    prompt = build_chain_of_thought_prompt("SAMPLE TEXT")
    assert isinstance(prompt, str)
    assert "SAMPLE TEXT" in prompt
    assert "step by step" in prompt.lower()
    
def fake_pipe(messages, **kwargs):
    reply = "element1:\n  name: Docker daemon\n  requirements:\n    - Ensure a thing"
    return [{"generated_text": [{"role": "assistant", "content": reply}]}]


def test_extract_kdes():
    text = "1.1.1 Ensure a thing\nDescription: x\n1.1.2 Ensure other thing\nDescription: y"
    kdes, records = extract_kdes(text, "zero-shot", pipe=fake_pipe)
    assert kdes == {"element1": {"name": "Docker daemon", "requirements": ["Ensure a thing"]}}
    assert len(records) == 1


def test_save_llm_outputs(tmp_path):
    records = [{"llm_name": "m", "prompt": "p", "prompt_type": "zero-shot", "output": "o"}]
    out = save_llm_outputs(records, str(tmp_path / "log.txt"))
    content = out.read_text(encoding="utf-8")
    for header in ("*LLM Name*", "*Prompt Used*", "*Prompt Type*", "*LLM Output*"):
        assert header in content
        
def test_load_documents_rejects_bad_input(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_documents(str(tmp_path / "a.pdf"), str(tmp_path / "b.pdf"))