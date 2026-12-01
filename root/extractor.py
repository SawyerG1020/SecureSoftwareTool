import re
from pathlib import Path
from pypdf import PdfReader
import yaml

_HEADING = re.compile(r"^\s*(\d+(?:\.\d+)+)\s+(Ensure .+)$", re.MULTILINE)


def read_pdf(p):
    path = Path(p)
    if not path.is_file():
        raise FileNotFoundError(f"Not found: {p}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"Not a PDF: {p}")
    text = "\n".join(pg.extract_text() or "" for pg in PdfReader(path).pages)
    if not text.strip():
        raise ValueError(f"No extractable text: {p}")
    return text

def load_documents(path1, path2):
    return read_pdf(path1), read_pdf(path2)

def _trim_chunk(chunk: str) -> str:
    chunk = re.split(r"\n\s*Rationale:", chunk)[0]
    chunk = re.sub(r"Profile Applicability:\s*\n(?:\s*•[^\n]*\n?)+", "", chunk)
    parts = re.split(r"\n?\s*Description:", chunk, maxsplit=1)
    header = " ".join(parts[0].split())       
    header = re.sub(r"\s*\((?:Manual|Automated)\)", "", header)   
    if len(parts) == 2:
        return f"{header}\nDescription: {parts[1].strip()}"
    return header

def chunk_by_recommendation(text: str, max_chars: int = 1500) -> list[str]:
    lines = [
        ln for ln in text.splitlines()
        if "...." not in ln and not re.match(r"^\s*Page \d+\s*$", ln)
    ]
    text = "\n".join(lines)

    matches = list(_HEADING.finditer(text))
    best = {}  # rule number -> longest chunk
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        chunk = text[m.start():end].strip()
        num = m.group(1)
        if num not in best or len(chunk) > len(best[num]):
            best[num] = chunk

    key = lambda n: [int(x) for x in n.split(".")]
    return [_trim_chunk(best[n])[:max_chars] for n in sorted(best, key=key)]


def build_zero_shot_prompt(text: str) -> str:
    return (
        "You are a security analyst reading a CIS Docker Benchmark document.\n"
        "Identify the key data elements (KDEs) in the text below. A KDE is a "
        "specific configuration area or object that the recommendations apply to, "
        "such as 'Docker daemon', 'container images', or 'Dockerfile'. "
        "One KDE can map to multiple requirements.\n\n"
        "Rules:\n"
        "- Each requirement must be the title of a recommendation copied from TEXT "
        "(the sentence starting with 'Ensure', without the rule number).\n"
        "- Never use numbers or placeholders as requirements.\n"
        "- Only use information that appears in TEXT.\n\n"
        "Return ONLY YAML in exactly this format:\n"
        "element1:\n"
        "  name: <KDE name>\n"
        "  requirements:\n"
        "    - <recommendation title>\n"
        "element2:\n"
        "  name: ...\n\n"
        "Do not add explanations.\n\n"
        f"TEXT:\n{text}"
    )


def build_few_shot_prompt(text: str) -> str:
    return (
        "You are a security analyst reading a CIS Docker Benchmark document.\n"
        "Identify the key data elements (KDEs) in the text. A KDE is a specific "
        "configuration area or object that recommendations apply to. "
        "One KDE can map to multiple requirements.\n"
        "Each requirement must be a recommendation title copied from TEXT. "
        "The example below is only a format guide about a different system: "
        "do NOT reuse its names or requirements. Only use information that "
        "appears in TEXT.\n"
        "Return ONLY YAML, with no explanations.\n\n"
        "EXAMPLE TEXT:\n"
        "3.1 Ensure SSH root login is disabled\n"
        "Description: Direct root login over SSH should not be permitted.\n"
        "3.2 Ensure SSH idle timeout is configured\n"
        "Description: Idle SSH sessions should be closed automatically.\n"
        "4.1 Ensure the web server runs as a non-root user\n"
        "Description: The web server process should not run with root privileges.\n\n"
        "EXAMPLE OUTPUT:\n"
        "element1:\n"
        "  name: SSH server\n"
        "  requirements:\n"
        "    - Ensure SSH root login is disabled\n"
        "    - Ensure SSH idle timeout is configured\n"
        "element2:\n"
        "  name: Web server process\n"
        "  requirements:\n"
        "    - Ensure the web server runs as a non-root user\n\n"
        f"TEXT:\n{text}\n\nOUTPUT:\n"
    )


def build_chain_of_thought_prompt(text: str) -> str:
    return (
        "You are a security analyst reading a CIS Docker Benchmark document.\n"
        "Identify the key data elements (KDEs) in the text. A KDE is a specific "
        "configuration area or object that recommendations apply to. "
        "One KDE can map to multiple requirements.\n\n"
        "Think step by step, writing each step on its own line:\n"
        "Step 1: List the recommendation titles in TEXT (sentences starting with 'Ensure').\n"
        "Step 2: For each title, say what Docker component it applies to.\n"
        "Step 3: Group titles that apply to the same component and name the group.\n"
        "Then write the line FINAL YAML: followed by the answer in this format:\n"
        "element1:\n"
        "  name: <KDE name>\n"
        "  requirements:\n"
        "    - <recommendation title>\n\n"
        "Requirements must be recommendation titles copied from TEXT, never "
        "numbers or placeholders.\n\n"
        f"TEXT:\n{text}\n"
    )
    
    
MODEL_NAME = "google/gemma-3-1b-it"

PROMPT_BUILDERS = {
    "zero-shot": build_zero_shot_prompt,
    "few-shot": build_few_shot_prompt,
    "chain-of-thought": build_chain_of_thought_prompt,
}

_pipe = None


def load_model():
    global _pipe
    if _pipe is None:
        from transformers import pipeline  
        _pipe = pipeline("text-generation", model=MODEL_NAME, device_map="auto")
    return _pipe


def run_llm(prompt: str, pipe=None, max_new_tokens: int = 768) -> str:
    pipe = pipe or load_model()
    messages = [{"role": "user", "content": prompt}]
    out = pipe(messages, max_new_tokens=max_new_tokens, do_sample=False)
    return out[0]["generated_text"][-1]["content"]

def _clean_requirement(r) -> str:
    r = re.sub(r"\s+", " ", str(r)).strip()
    return re.sub(r"\s*\((?:Manual|Automated)\)\s*$", "", r)

def parse_kdes(output: str, prompt_type: str) -> list[tuple[str, list[str]]]:
    if prompt_type == "chain-of-thought" and "FINAL YAML:" in output:
        output = output.split("FINAL YAML:")[-1]
    output = re.sub(r"```(?:yaml)?", "", output)
    try:
        data = yaml.safe_load(output)
    except yaml.YAMLError:
        return []
    result = []
    if isinstance(data, dict):
        for v in data.values():
            if isinstance(v, dict) and v.get("name"):
                reqs = v.get("requirements") or []
                if isinstance(reqs, str):
                    reqs = [reqs]
                result.append((str(v["name"]).strip(), [_clean_requirement(r) for r in reqs if r]))
    return result

def _chunk_title(chunk: str) -> str:
    header = re.split(r"\bDescription:", chunk)[0]
    header = " ".join(header.split())
    header = re.sub(r"^\d+(?:\.\d+)+\s+", "", header)
    return _clean_requirement(header)

def extract_kdes(text, prompt_type, pipe=None, chunks_per_call=3, max_chunks=None):
    builder = PROMPT_BUILDERS[prompt_type]
    chunks = chunk_by_recommendation(text)
    if max_chunks:
        chunks = chunks[:max_chunks]

    valid = {_chunk_title(c).lower() for c in chunks}

    merged = {}
    records = []
    for i in range(0, len(chunks), chunks_per_call):
        prompt = builder("\n\n".join(chunks[i:i + chunks_per_call]))
        print(f"[{prompt_type}] calling model on chunks {i}-{i + chunks_per_call}...", flush=True)
        output = run_llm(prompt, pipe)
        records.append({
            "llm_name": MODEL_NAME,
            "prompt": prompt,
            "prompt_type": prompt_type,
            "output": output,
        })
        for name, reqs in parse_kdes(output, prompt_type):
            reqs = [r for r in reqs if r.lower() in valid]
            if not reqs:
                continue
            entry = merged.setdefault(name.lower(), {"name": name, "requirements": []})
            for r in reqs:
                if r not in entry["requirements"]:
                    entry["requirements"].append(r)

    kdes = {f"element{n}": e for n, e in enumerate(merged.values(), 1)}
    return kdes, records


def save_kdes_yaml(kdes: dict, pdf_path: str, out_dir: str = "outputs") -> Path:
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    out = Path(out_dir) / f"{Path(pdf_path).stem}-kdes.yaml"
    with open(out, "w", encoding="utf-8") as f:
        yaml.safe_dump(kdes, f, sort_keys=False, allow_unicode=True)
    return out


def save_llm_outputs(records: list[dict], out_path: str = "outputs/llm_outputs.txt") -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for r in records:
            f.write(
                f"*LLM Name*\n{r['llm_name']}\n\n"
                f"*Prompt Used*\n{r['prompt']}\n\n"
                f"*Prompt Type*\n{r['prompt_type']}\n\n"
                f"*LLM Output*\n{r['output']}\n\n"
                + "=" * 60 + "\n\n"
            )
    return out


def run_task1(path1, path2, max_chunks=None, out_dir="outputs"):
    load_documents(path1, path2)  # validate both inputs before loading the model
    pipe = load_model()
    all_records = []
    cache = {}
    same_name = Path(path1).stem == Path(path2).stem
    yaml_paths = []
    for idx, path in enumerate((path1, path2), 1):
        key = str(Path(path).resolve())
        if key not in cache:
            text = read_pdf(path)
            combined = {}
            for ptype in PROMPT_BUILDERS:
                kdes, records = extract_kdes(text, ptype, pipe, max_chunks=max_chunks)
                all_records += records
                for e in kdes.values():
                    entry = combined.setdefault(
                        e["name"].lower(), {"name": e["name"], "requirements": []}
                    )
                    for r in e["requirements"]:
                        if r not in entry["requirements"]:
                            entry["requirements"].append(r)
                save_llm_outputs(all_records, Path(out_dir) / "llm_outputs.txt")
            cache[key] = {f"element{n}": e for n, e in enumerate(combined.values(), 1)}
        name = Path(path)
        if same_name:
            name = name.with_name(f"{name.stem}-input{idx}{name.suffix}")
        yaml_paths.append(save_kdes_yaml(cache[key], name, out_dir))
    return yaml_paths[0], yaml_paths[1]
