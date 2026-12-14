# Empirical Evaluation & Architectural Extension of Local SWE Agents

- **Student Name:** Kareem Ezzaldin
- **University ID:** `202201972`
- **GitHub Repository:** [KareemEzzaldin/swe-agent-eval-202201972](https://github.com/KareemEzzaldin/swe-agent-eval-202201972)
- **Course:** SW403 â€” AI in Modern Software Engineering (Fall 2026)

---

## 1. Environment Fingerprinting

- **CPU:** AMD Ryzen 5 5600X (6-Core / 12-Thread)
- **GPU:** NVIDIA GeForce RTX 3050 (8GB VRAM)
- **RAM:** 32 GB DDR4
- **OS:** Windows 11 with Docker Desktop (WSL2 Backend)
- **Docker Version:** `<Paste output of: docker --version>`
- **OpenHands Version / Image:** `docker.all-hands.dev/all-hands-ai/openhands:0.30` (Runtime: `0.30-nikolaik`)
- **Ollama Version:** `<Paste output of: ollama --version>`
- **Ollama Base & Cust
om Model SHA256 Digests:** `<Paste output of: ollama list>`

---

## 2. Repository Structure

```text
swe-agent-eval-202201972/
â”œâ”€â”€ README.md                       # Hardware specs, setup guide, CLI commands, model digests
â”œâ”€â”€ requirements.txt                # Python dependencies for harness, analysis, and proxy
â”œâ”€â”€ manifests/
â”‚   â”œâ”€â”€ sample_benchmark.py         # Deterministic ID-seeded sampling script (Part 1)
â”‚   â”œâ”€â”€ assigned_instances.json     # 4 sampled SWE-bench Lite instances (Part 1)
â”‚   â””â”€â”€ live_repo_manifest.json     # Claimed repo URL, 4 PR links, base SHAs, issue prompts (Part 1)
â”œâ”€â”€ harness/
â”‚   â”œâ”€â”€ docker-compose.yml          # Containerized OpenHands + LiteLLM + Ollama setup (Part 1)
â”‚   â”œâ”€â”€ Modelfile                   # Exact Ollama model parameters (context length, temperature) (Part 1)
â”‚   â””â”€â”€ run_eval.py                 # Automated patch application & test-suite runner (Part 1)
â”œâ”€â”€ analysis/
â”‚   â”œâ”€â”€ parse_trajectories.py       # Script computing Pass@1, steps, tokens, latency (Part 2)
â”‚   â””â”€â”€ failure_taxonomy.csv        # Per-instance failure classification with evidence links (Part 2)
â”œâ”€â”€ intervention/
â”‚   â””â”€â”€ proxy_server.py             # Track B: HTTP reliability proxy middleware (Part 3)
â”œâ”€â”€ results/
â”‚   â”œâ”€â”€ baseline/                   # Raw OpenHands JSON trajectories, .patch files, test logs
â”‚   â””â”€â”€ intervention/               # Post-intervention trajectories, .patch files, test logs
â””â”€â”€ report/
    â””â”€â”€ report.pdf                  # Compiled 4-6 page IEEE/ACM-style technical report (Part 4)
```

---

## 3. Setup Instructions

```bash
# 1. Clone the repository
git clone [https://github.com/KareemEzzaldin/swe-agent-eval-202201972.git](https://github.com/KareemEzzaldin/swe-agent-eval-202201972.git)
cd swe-agent-eval-202201972

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Pull the base local model and build the deterministic Ollama model
ollama pull qwen2.5-coder:7b
ollama create swe-agent-16k -f harness/Modelfile

# 4. Generate deterministic SWE-bench Lite sample (seed = 202201972)
python manifests/sample_benchmark.py
```

---

## 4. Exact CLI Commands (Execution Pipeline)

### Part 1 & 2: Baseline Evaluation & Trajectory Analysis
```bash
# Run headless OpenHands agent and automated test evaluation on all 8 tasks
python harness/run_eval.py \
  --mode baseline \
  --phase all \
  --model openai/swe-agent-16k \
  --base-url [http://host.docker.internal:11434/v1](http://host.docker.internal:11434/v1)

# Parse raw trajectories and compute Pass@1, Mean Steps, Tokens, and Wall-Clock Latency
python analysis/parse_trajectories.py --mode baseline
```

### Part 3: Architectural Intervention (Proxy Middleware) & Ablation Study
```bash
# Terminal 1: Start the reliability proxy middleware on port 8000
python intervention/proxy_server.py

# Terminal 2: Re-run the exact same 8 tasks routed through the proxy middleware
python harness/run_eval.py \
  --mode intervention \
  --phase all \
  --model openai/swe-agent-16k \
  --base-url [http://host.docker.internal:8000/v1](http://host.docker.internal:8000/v1)

# Parse post-intervention trajectories for before/after comparison
python analysis/parse_trajectories.py --mode intervention
```

---

## 5. Submission Tag

- **Release Tag:** `v1.0-submission`
