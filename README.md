# Secure Software Project

## Team
1. Sawyer Guarisco (seg0083@auburn.edu) [904302328]
2. Drake Potier (dep0031@auburn.edu) [904292566]
3. Charlie Kemner (cwk0026@auburn.edu) [904305957]

## LLM
Gemma-3-1B (`google/gemma-3-1b-it`), run locally via Hugging Face `transformers`.

## How to Run
Prerequisites: Python 3.12, [Hadolint](https://github.com/hadolint/hadolint) on `PATH`,
and the Dockerfile dataset at `data/dockerfiles.zip` (not committed).
Gemma-3 is a gated model: accept its license on Hugging Face and run `huggingface-cli login` once.

```bash
python3 -m venv comp5700-venv
source comp5700-venv/bin/activate        
cd SecureSoftwareTool
python3 install.py                   
```

Then run the binary on any input pair:

```bash
./dist/secure-software-tool data/docker-cis-v0.pdf data/docker-cis-v1.pdf   # Input-1
./dist/secure-software-tool data/docker-cis-v0.pdf data/docker-cis-v2.pdf   # Input-2
./dist/secure-software-tool data/docker-cis-v1.pdf data/docker-cis-v2.pdf   # Input-3
./dist/secure-software-tool data/docker-cis-v1.pdf data/docker-cis-v1.pdf   # Input-4
./dist/secure-software-tool data/docker-cis-v2.pdf data/docker-cis-v2.pdf   # Input-5
```
## Tests
```bash
python -m pytest -v
```
Tests run in GitHub Actions on every push and pull request, and locally after every
`git pull` via the post-merge hook that `install.py` 
