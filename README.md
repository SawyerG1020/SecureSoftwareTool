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
cd SecureSoftwareTool
python3 -m venv comp5700-venv
source comp5700-venv/bin/activate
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

The automated test suite can be executed using:

```bash
python -m pytest -v
```

The project contains 14 automated unit tests:

| Component | Test Cases |
|---|---:|
| Extractor | 7 |
| Comparator | 3 |
| Executor | 4 |
| Total | 14 |

Tests run automatically through GitHub Actions on pushes and pull requests. The installation script also configures a local post-merge Git hook that executes the test suite following a successful merge-based Git pull.

The unit tests use simulated LLM and Hadolint responses to validate individual components without requiring a complete dataset scan.


## Dockerfile Analysis Results

A full dataset scan was performed using the extracted differences between `docker-cis-v0.pdf` and `docker-cis-v1.pdf`. The identified differences were mapped to Hadolint rule DL3009.

| Metric | Result |
|---|---:|
| Dockerfiles attempted | 397,567 |
| Dockerfiles successfully analyzed | 397,565 |
| Dockerfiles with analysis errors | 2 |
| Dockerfiles with violations | 70,551 |
| Total violations | 84,033 |
| Hadolint version | 2.15.1 |

The aggregated results are available in `outputs/scan-results.csv` with the following fields:

`FilePath, DefaultSeverity, RULEID, COUNT`

The Executor implements batch processing and error recovery to prevent individual Dockerfile analysis failures from terminating the entire scan. The two Dockerfiles that encountered internal Hadolint errors are documented in `outputs/scan-errors.txt`.

## Known Limitations

- LLM-based extraction may produce incomplete or inconsistent security requirements.
- CIS requirements and Hadolint rules do not always have direct one-to-one mappings.
- Hadolint may internally evaluate additional rules even when findings are restricted to the selected rules.
- Full dataset execution may require significant processing time depending on the input combination and available hardware.
- Dockerfiles that cause internal Hadolint errors are logged and excluded from the final scan results.
