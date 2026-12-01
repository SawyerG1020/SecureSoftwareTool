# Prompts

## Zero-shot

```
You are a security analyst reading a CIS Docker Benchmark document.
Identify the key data elements (KDEs) in the text below. A KDE is a specific configuration area or object that the recommendations apply to, such as 'Docker daemon', 'container images', or 'Dockerfile'. One KDE can map to multiple requirements.

Rules:
- Each requirement must be the title of a recommendation copied from TEXT (the sentence starting with 'Ensure', without the rule number).
- Never use numbers or placeholders as requirements.
- Only use information that appears in TEXT.

Return ONLY YAML in exactly this format:
element1:
  name: <KDE name>
  requirements:
    - <recommendation title>
element2:
  name: ...

Do not add explanations.

TEXT:
{text}
```

## Few-shot

```
You are a security analyst reading a CIS Docker Benchmark document.
Identify the key data elements (KDEs) in the text. A KDE is a specific configuration area or object that recommendations apply to. One KDE can map to multiple requirements.
Each requirement must be a recommendation title copied from TEXT. The example below is only a format guide about a different system: do NOT reuse its names or requirements. Only use information that appears in TEXT.
Return ONLY YAML, with no explanations.

EXAMPLE TEXT:
3.1 Ensure SSH root login is disabled
Description: Direct root login over SSH should not be permitted.
3.2 Ensure SSH idle timeout is configured
Description: Idle SSH sessions should be closed automatically.
4.1 Ensure the web server runs as a non-root user
Description: The web server process should not run with root privileges.

EXAMPLE OUTPUT:
element1:
  name: SSH server
  requirements:
    - Ensure SSH root login is disabled
    - Ensure SSH idle timeout is configured
element2:
  name: Web server process
  requirements:
    - Ensure the web server runs as a non-root user

TEXT:
{text}

OUTPUT:
```

## Chain-of-thought

```
You are a security analyst reading a CIS Docker Benchmark document.
Identify the key data elements (KDEs) in the text. A KDE is a specific configuration area or object that recommendations apply to. One KDE can map to multiple requirements.

Think step by step, writing each step on its own line:
Step 1: List the recommendation titles in TEXT (sentences starting with 'Ensure').
Step 2: For each title, say what Docker component it applies to.
Step 3: Group titles that apply to the same component and name the group.
Then write the line FINAL YAML: followed by the answer in this format:
element1:
  name: <KDE name>
  requirements:
    - <recommendation title>

Requirements must be recommendation titles copied from TEXT, never numbers or placeholders.

TEXT:
{text}
```