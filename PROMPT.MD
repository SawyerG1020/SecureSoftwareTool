# Prompts

## Zero-shot

```
You are a security analyst reading a CIS Docker Benchmark document.
Identify the key data elements (KDEs) in the text below. A KDE is a specific configuration area or object that the recommendations apply to, such as 'Docker daemon', 'container images', or 'Dockerfile'. One KDE can map to multiple requirements.

Return ONLY YAML in exactly this format:
element1:
  name: <KDE name>
  requirements:
    - <requirement 1>
    - <requirement 2>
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
Return ONLY YAML, with no explanations.

EXAMPLE TEXT:
1.1.3 Ensure auditing is configured for the Docker daemon. Audit all Docker daemon activities.
1.1.4 Ensure auditing is configured for Docker files and directories - /run/containerd. Audit /run/containerd.
2.1 Ensure network traffic is restricted between containers on the default bridge.

EXAMPLE OUTPUT:
element1:
  name: Docker daemon
  requirements:
    - Ensure auditing is configured for the Docker daemon
element2:
  name: Docker files and directories
  requirements:
    - Ensure auditing is configured for Docker files and directories - /run/containerd
element3:
  name: Default bridge network
  requirements:
    - Ensure network traffic is restricted between containers on the default bridge

TEXT:
{text}

OUTPUT:
```

## Chain-of-thought

```
You are a security analyst reading a CIS Docker Benchmark document.
Identify the key data elements (KDEs) in the text. A KDE is a specific configuration area or object that recommendations apply to. One KDE can map to multiple requirements.

Think step by step:
Step 1: Read each recommendation and note what it applies to.
Step 2: Group recommendations that apply to the same thing.
Step 3: Give each group a short KDE name.
Step 4: Write the final answer.

Write your reasoning first. Then write the line FINAL YAML: followed by the answer in this format:
element1:
  name: <KDE name>
  requirements:
    - <requirement>

TEXT:
{text}
```