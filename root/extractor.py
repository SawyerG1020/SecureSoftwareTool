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
    return [best[n][:max_chars] for n in sorted(best, key=key)]


def build_zero_shot_prompt(text: str) -> str:
    return (
        "You are a security analyst reading a CIS Docker Benchmark document.\n"
        "Identify the key data elements (KDEs) in the text below. A KDE is a "
        "specific configuration area or object that the recommendations apply to, "
        "such as 'Docker daemon', 'container images', or 'Dockerfile'. "
        "One KDE can map to multiple requirements.\n\n"
        "Return ONLY YAML in exactly this format:\n"
        "element1:\n"
        "  name: <KDE name>\n"
        "  requirements:\n"
        "    - <requirement 1>\n"
        "    - <requirement 2>\n"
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
        "Return ONLY YAML, with no explanations.\n\n"
        "EXAMPLE TEXT:\n"
        "1.1.3 Ensure auditing is configured for the Docker daemon. "
        "Audit all Docker daemon activities.\n"
        "1.1.4 Ensure auditing is configured for Docker files and directories "
        "- /run/containerd. Audit /run/containerd.\n"
        "2.1 Ensure network traffic is restricted between containers on the "
        "default bridge.\n\n"
        "EXAMPLE OUTPUT:\n"
        "element1:\n"
        "  name: Docker daemon\n"
        "  requirements:\n"
        "    - Ensure auditing is configured for the Docker daemon\n"
        "element2:\n"
        "  name: Docker files and directories\n"
        "  requirements:\n"
        "    - Ensure auditing is configured for Docker files and directories - /run/containerd\n"
        "element3:\n"
        "  name: Default bridge network\n"
        "  requirements:\n"
        "    - Ensure network traffic is restricted between containers on the default bridge\n\n"
        f"TEXT:\n{text}\n\nOUTPUT:\n"
    )
    
def build_chain_of_thought_prompt(text: str) -> str:
    return (
    "You are a security analyst reading a CIS Docker Benchmark document.\n"
    "Identify the key data elements (KDEs) in the text. A KDE is a specific "
    "configuration area or object that recommendations apply to. "
    "One KDE can map to multiple requirements.\n\n"
    "Think step by step:\n"
    "Step 1: Read each recommendation and note what it applies to.\n"
    "Step 2: Group recommendations that apply to the same thing.\n"
    "Step 3: Give each group a short KDE name.\n"
    "Step 4: Write the final answer.\n\n"
    "Write your reasoning first. Then write the line FINAL YAML: followed by "
    "the answer in this format:\n"
    "element1:\n"
    "  name: <KDE name>\n"
    "  requirements:\n"
    "    - <requirement>\n\n"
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


def run_llm(prompt: str, pipe=None, max_new_tokens: int = 512) -> str:
    pipe = pipe or load_model()
    messages = [{"role": "user", "content": prompt}]
    out = pipe(messages, max_new_tokens=max_new_tokens, do_sample=False)
    return out[0]["generated_text"][-1]["content"]


def run_kdes(output: str, prompt_type: str) -> list[tuple[str, list[str]]]:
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
                result.append((str(v["name"]).strip(), [str(r).strip() for r in reqs if r]))
    return result


def extract_kdes(text, prompt_type, pipe=None, chunks_per_call=10, max_chunks=None):
    builder = PROMPT_BUILDERS[prompt_type]
    chunks = chunk_by_recommendation(text)
    if max_chunks:
        chunks = chunks[:max_chunks]

    merged = {}   
    records = []
    for i in range(0, len(chunks), chunks_per_call):
        prompt = builder("\n\n".join(chunks[i:i + chunks_per_call]))
        output = run_llm(prompt, pipe)
        records.append({
            "llm_name": MODEL_NAME,
            "prompt": prompt,
            "prompt_type": prompt_type,
            "output": output,
        })
        for name, reqs in run_kdes(output, prompt_type):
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


def run_task1(path1, path2, yaml_prompt_type="few-shot", max_chunks=None, out_dir="outputs"):
    pipe = load_model()
    all_records = []
    for path in (path1, path2):
        text = read_pdf(path)
        for ptype in PROMPT_BUILDERS:
            kdes, records = extract_kdes(text, ptype, pipe, max_chunks=max_chunks)
            all_records += records
            if ptype == yaml_prompt_type:
                save_kdes_yaml(kdes, path, out_dir)
    save_llm_outputs(all_records, Path(out_dir) / "llm_outputs.txt")
    
    