import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
HARNESS_DIR = Path(__file__).resolve().parent
MANIFESTS_DIR = ROOT_DIR / "manifests"
WORKSPACES_DIR = ROOT_DIR / "workspaces"
RESULTS_DIR = ROOT_DIR / "results"

OPENHANDS_IMAGE = "docker.openhands.dev/openhands/openhands:latest"
MAX_ITERATIONS = 30
TEST_TIMEOUT_SEC = 300


def run_cmd(cmd, cwd=None, env=None, timeout=None):
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        timeout=timeout
    )


def load_all_tasks(track_filter=None):
    tasks = []
    bench_file = MANIFESTS_DIR / "assigned_instances.json"
    if bench_file.exists():
        tasks.extend(json.loads(bench_file.read_text(encoding="utf-8")))

    live_file = MANIFESTS_DIR / "live_repo_manifest.json"
    if live_file.exists():
        live_data = json.loads(live_file.read_text(encoding="utf-8"))
        tasks.extend(live_data.get("instances", []))

    if track_filter:
        tasks = [t for t in tasks if t.get("track") == track_filter]
    return tasks


def prepare_workspace(task):
    WORKSPACES_DIR.mkdir(parents=True, exist_ok=True)
    ws_path = WORKSPACES_DIR / task["instance_id"]

    if not ws_path.exists():
        print(f"  [Git] Cloning {task['repo_url']}...")
        res = run_cmd(["git", "clone", task["repo_url"], str(ws_path)])
        if res.returncode != 0:
            raise RuntimeError(f"Clone failed: {res.stderr}")

    run_cmd(["git", "reset", "--hard"], cwd=ws_path)
    run_cmd(["git", "clean", "-fd"], cwd=ws_path)
    res = run_cmd(["git", "checkout", task["base_commit"]], cwd=ws_path)
    if res.returncode != 0:
        raise RuntimeError(f"Checkout failed for {task['base_commit']}: {res.stderr}")

    return ws_path


def run_agent(task, mode_dir: Path, llm_model: str, llm_base_url: str):
    instance_id = task["instance_id"]
    ws_path = prepare_workspace(task)

    traj_dir = mode_dir / f"{instance_id}_traj"
    traj_dir.mkdir(parents=True, exist_ok=True)

    prompt = (
        f"Resolve the following software issue in the repository located at /workspace.\n"
        f"1. Explore the codebase and locate the root cause.\n"
        f"2. Reproduce the bug using terminal commands or a minimal reproduction script.\n"
        f"3. Edit the source files to fix the bug and run existing tests to verify no regressions occur.\n\n"
        f"Issue Description:\n{task['problem_statement']}"
    )
    prompt_file = traj_dir / "prompt.txt"
    prompt_file.write_text(prompt, encoding="utf-8")

    docker_cmd = [
        "docker", "run", "--rm",
        "--entrypoint", "/app/.venv/bin/python",
        "--add-host=host.docker.internal:host-gateway",
        "-e", "OPENHANDS_SUPPRESS_BANNER=1",
        "-e", "LLM_API_KEY=ollama",
        "-v", f"{ws_path.as_posix()}:/workspace",
        "-v", f"{traj_dir.as_posix()}:/trajectories",
        "-v", f"{HARNESS_DIR.as_posix()}:/harness:ro",
        OPENHANDS_IMAGE,
        "/harness/agent_runner.py",
        "--prompt-file", "/trajectories/prompt.txt",
        "--model", llm_model,
        "--base-url", llm_base_url,
        "--max-iterations", str(MAX_ITERATIONS),
        "--output-traj", "/trajectories/trajectory.json"
    ]

    print(f"  [Agent] Running OpenHands SDK on {instance_id} (max_iter={MAX_ITERATIONS})...")
    start_time = time.time()
    try:
        proc = run_cmd(docker_cmd, timeout=1800)
        exit_code = proc.returncode
        stdout_txt, stderr_txt = proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        exit_code = -1
        stdout_txt = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        stderr_txt = "TIMEOUT after 1800s"

    elapsed = round(time.time() - start_time, 2)

    agent_log_path = mode_dir / f"{instance_id}_agent.log"
    agent_log_path.write_text(
        f"EXIT_CODE: {exit_code}\n--- STDOUT ---\n{stdout_txt}\n--- STDERR ---\n{stderr_txt}\n",
        encoding="utf-8"
    )
    if exit_code != 0:
        err_lines = (stderr_txt or stdout_txt).strip().splitlines()[-3:]
        print(f"  [Agent Warning] Exit code ({exit_code}): {' | '.join(err_lines)}")

    raw_traj = traj_dir / "trajectory.json"
    final_traj_dst = mode_dir / f"{instance_id}.json"
    if raw_traj.exists():
        shutil.copy2(raw_traj, final_traj_dst)

    diff_res = run_cmd(["git", "diff"], cwd=ws_path)
    patch_path = mode_dir / f"{instance_id}.patch"
    patch_path.write_text(diff_res.stdout, encoding="utf-8")

    meta = {
        "instance_id": instance_id,
        "track": task["track"],
        "llm_model": llm_model,
        "llm_base_url": llm_base_url,
        "wall_clock_sec": elapsed,
        "agent_exit_code": exit_code,
        "patch_bytes": len(diff_res.stdout.encode("utf-8"))
    }
    (mode_dir / f"{instance_id}_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"  [Agent] Finished {instance_id} in {elapsed}s | Patch size: {meta['patch_bytes']} bytes")


def evaluate_patch(task, mode_dir: Path):
    instance_id = task["instance_id"]
    ws_path = prepare_workspace(task)
    patch_path = mode_dir / f"{instance_id}.patch"
    log_path = mode_dir / f"{instance_id}_test.log"

    if not patch_path.exists() or patch_path.stat().st_size == 0:
        log_path.write_text("STATUS: FAIL\nREASON: Empty patch generated.\n", encoding="utf-8")
        print(f"  [Eval] {instance_id}: FAIL (Empty patch)")
        return

    apply_agent = run_cmd(["git", "apply", "--whitespace=nowarn", str(patch_path)], cwd=ws_path)
    if apply_agent.returncode != 0:
        log_path.write_text(
            f"STATUS: FAIL\nREASON: Candidate patch failed to apply.\n{apply_agent.stderr}\n",
            encoding="utf-8"
        )
        print(f"  [Eval] {instance_id}: FAIL (Patch apply error)")
        return

    test_patch_content = task.get("test_patch", "").strip()
    if test_patch_content:
        tmp_test_patch = mode_dir / f"{instance_id}_ground_truth_test.patch"
        tmp_test_patch.write_text(test_patch_content + "\n", encoding="utf-8")
        apply_test = run_cmd(["git", "apply", "--whitespace=nowarn", str(tmp_test_patch)], cwd=ws_path)
        if apply_test.returncode != 0:
            log_path.write_text(
                f"STATUS: ERROR\nREASON: Ground-truth test_patch failed to apply.\n{apply_test.stderr}\n",
                encoding="utf-8"
            )
            print(f"  [Eval] {instance_id}: ERROR (Test patch apply error)")
            return

    test_cmd = task.get("test_command", "pytest")
    eval_docker_cmd = [
        "docker", "run", "--rm",
        "-v", f"{ws_path.as_posix()}:/repo",
        "-w", "/repo",
        "python:3.11-slim",
        "bash", "-c",
        f"pip install -q -e . pytest 2>/dev/null || true; {test_cmd}"
    ]

    try:
        test_res = run_cmd(eval_docker_cmd, timeout=TEST_TIMEOUT_SEC)
        passed = (test_res.returncode == 0)
        status = "PASS" if passed else "FAIL"
        log_content = (
            f"STATUS: {status}\n"
            f"COMMAND: {test_cmd}\n"
            f"EXIT_CODE: {test_res.returncode}\n"
            f"--- STDOUT ---\n{test_res.stdout}\n"
            f"--- STDERR ---\n{test_res.stderr}\n"
        )
        log_path.write_text(log_content, encoding="utf-8")
        print(f"  [Eval] {instance_id}: {status}")
    except subprocess.TimeoutExpired:
        log_path.write_text(f"STATUS: FAIL\nREASON: Test execution timed out ({TEST_TIMEOUT_SEC}s).\n", encoding="utf-8")
        print(f"  [Eval] {instance_id}: FAIL (Timeout)")


def main():
    parser = argparse.ArgumentParser(description="SWE Agent Evaluation Harness")
    parser.add_argument("--mode", choices=["baseline", "intervention"], required=True)
    parser.add_argument("--phase", choices=["all", "run", "eval"], default="all")
    parser.add_argument("--model", default="openai/swe-agent-16k")
    parser.add_argument("--base-url", default="http://host.docker.internal:11434/v1")
    parser.add_argument("--track", choices=["benchmark", "real_world"], default=None)
    parser.add_argument("--only", help="Run only a specific instance_id", default=None)
    args = parser.parse_args()

    mode_dir = RESULTS_DIR / args.mode
    mode_dir.mkdir(parents=True, exist_ok=True)

    tasks = load_all_tasks(track_filter=args.track)
    if args.only:
        tasks = [t for t in tasks if t["instance_id"] == args.only]

    print(f"=== Running Harness | Mode: {args.mode} | Tasks: {len(tasks)} | Model: {args.model} ===")
    for task in tasks:
        print(f"\n>>> Task: {task['instance_id']} ({task['track']})")
        if args.phase in ("all", "run"):
            run_agent(task, mode_dir, args.model, args.base_url)
        if args.phase in ("all", "eval"):
            evaluate_patch(task, mode_dir)


if __name__ == "__main__":
    main()