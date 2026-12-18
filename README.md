# Empirical Evaluation & Architectural Extension of Local SWE Agents

- **Student Name:** Kareem Ezzaldin
- **University ID:** `202201972`
- **GitHub Repository:** [KareemEzzaldin/swe-agent-eval-202201972](https://github.com/KareemEzzaldin/swe-agent-eval-202201972)
- **Course:** SW403 — AI in Modern Software Engineering (Fall 2026)

---

## 1. Environment Fingerprinting

- **CPU:** AMD Ryzen 5 5600X (6-Core / 12-Thread)
- **GPU:** NVIDIA GeForce RTX 3050 (8GB VRAM)
- **RAM:** 32 GB DDR4
- **OS:** Windows 11 with Docker Desktop (WSL2 Backend)
- **Docker Version:** `Docker version 29.10.1, build c48360f`
- **OpenHands Version / Image:** `docker.openhands.dev/openhands/openhands:latest` (OpenHands SDK `v1.36.0`)
- **Ollama Version:** `ollama version is 0.32.9`
- **Ollama Base & Custom Model SHA256 Digests (`ollama list`):**

```text
NAME                           ID              SIZE
qwen2.5-coder:7b               dae161e27b0e    4.7 GB
swe-agent-16k:latest           ee2a866ded48    4.7 GB
swe-agent-32k:latest           095b7f047892    4.7 GB
```

---

## 2. Repository Structure

```text
swe-agent-eval-202201972/
├── .gitignore
├── README.md                              # Hardware specs, setup guide, CLI commands, model digests
├── requirements.txt                       # Python dependencies for harness, analysis, and proxy
├── manifests/
│   ├── sample_benchmark.py                # Deterministic ID-seeded sampling script (Part 1)
│   ├── assigned_instances.json            # 4 sampled SWE-bench instances (django, scikit-learn) (Part 1)
│   ├── fetch_live_prs.py                  # GitHub PR & test_patch extractor (Part 1)
│   └── live_repo_manifest.json            # Claimed repo (pallets/click), 4 PR links, base SHAs, prompts (Part 1)
├── harness/
│   ├── docker-compose.yml                 # Containerized OpenHands + Ollama setup (Part 1)
│   ├── Modelfile                          # Deterministic 16K Ollama parameters (num_ctx=16384, temp=0.0) (Part 1)
│   ├── Modelfile.32k                      # Ablation 32K Ollama parameters (num_ctx=32768, temp=0.0) (Part 2)
│   ├── agent_runner.py                    # Headless OpenHands SDK trajectory runner (Part 1)
│   └── run_eval.py                        # Automated patch application & test-suite runner (Part 1)
├── analysis/
│   ├── parse_trajectories.py              # Script computing Pass@1, steps, tokens, latency (Part 2)
│   ├── metrics_baseline.csv               # Latest baseline run metrics (32K)
│   ├── metrics_baseline_16k.csv           # 16K baseline metrics (Part 2)
│   ├── metrics_baseline_32k.csv           # 32K context ablation metrics (Part 2)
│   ├── metrics_intervention.csv           # Post-proxy intervention metrics (Part 3)
│   └── failure_taxonomy.csv               # Per-instance failure classification with step evidence (Part 2)
├── intervention/
│   ├── proxy_server.py                    # HTTP reliability proxy middleware (FastAPI, port 8000) (Part 3)
│   └── proxy_interventions.jsonl          # Log of 46 automated protocol/schema repairs (Part 3)
├── results/
│   ├── baseline_16k_backup/               # Preserved 16K baseline JSON trajectories, .patch files, test logs
│   ├── baseline/                          # Latest baseline (32K ablation) trajectories, .patch files, test logs
│   └── intervention/                      # Post-intervention trajectories, .patch files, test logs
└── report/
    └── report.pdf                         # Compiled IEEE-style technical report (Part 4)
```

---

## 3. Setup Instructions

```bash
# 1. Clone the repository
git clone [https://github.com/KareemEzzaldin/swe-agent-eval-202201972.git](https://github.com/KareemEzzaldin/swe-agent-eval-202201972.git)
cd swe-agent-eval-202201972

# 2. Create and activate a virtual environment, then install dependencies
python -m venv .venv
# Windows (PowerShell): .\.venv\Scripts\Activate.ps1
# Linux/macOS:          source .venv/bin/activate
pip install -r requirements.txt

# 3. Pull the base local model and build the deterministic Ollama models
ollama pull qwen2.5-coder:7b
ollama create swe-agent-16k -f harness/Modelfile
ollama create swe-agent-32k -f harness/Modelfile.32k

# 4. (Optional) Re-run deterministic SWE-bench sampling (seed = 202201972)
# Pre-generated manifests are already committed under manifests/
python manifests/sample_benchmark.py
```

---

## 4. Exact CLI Commands (Execution Pipeline)

### Part 1 & 2: Baseline Evaluation (16K), Context Ablation (32K) & Trajectory Analysis
```bash
# 1. Run 16K baseline evaluation on all 8 tasks
python harness/run_eval.py --mode baseline --phase all --model openai/swe-agent-16k --base-url [http://host.docker.internal:11434/v1](http://host.docker.internal:11434/v1)

# 2. Parse 16K trajectories and preserve backup before running 32K ablation
python analysis/parse_trajectories.py --mode baseline

# 3. Run 32K context ablation on the exact same 8 tasks
python harness/run_eval.py --mode baseline --phase all --model openai/swe-agent-32k --base-url [http://host.docker.internal:11434/v1](http://host.docker.internal:11434/v1)
python analysis/parse_trajectories.py --mode baseline
```

### Part 3: Architectural Intervention (Proxy Middleware)
```bash
# Terminal 1: Start the FastAPI reliability proxy middleware on port 8000
python intervention/proxy_server.py

# Terminal 2: Re-run the exact same 8 tasks routed through the proxy middleware
python harness/run_eval.py --mode intervention --phase all --model openai/swe-agent-16k --base-url [http://host.docker.internal:8000/v1](http://host.docker.internal:8000/v1)

# Parse post-intervention trajectories for before/after comparison
python analysis/parse_trajectories.py --mode intervention
```

---

## 5. Results Summary

| Configuration | Pass@1 | Mean Steps | Total Tokens | Mean Latency | Primary Failure Mode |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Baseline (16K)** | 0.00% (0/8) | 1.00 | 59,768 | 16.09s | Tool-call JSON leaked in plain text (`tool_calls=null`) |
| **Ablation (32K)** | 0.00% (0/8) | 1.00 | 59,807 | 14.90s | Identical Step-1 protocol collapse |
| **Proxy Intervention (16K)** | 0.00% (0/8) | **21.75** | 1,345,674 | 34.46s | 46 protocol repairs applied; shifted to 7B reasoning/horizon limits |

---

## 6. Submission Tag

- **Release Tag:** `v1.0-submission`
