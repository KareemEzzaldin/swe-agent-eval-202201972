import argparse
import json
from collections import Counter
from pathlib import Path
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT_DIR / "results"


def extract_events_and_stats(traj_data):
    if isinstance(traj_data, list):
        return traj_data, {}
    if isinstance(traj_data, dict):
        events = traj_data.get("events") or traj_data.get("history") or []
        stats = traj_data.get("stats") or {}
        return events, stats
    return [], {}


def is_action_event(ev: dict) -> bool:
    cls_name = str(ev.get("event_class", "") or ev.get("kind", ""))
    if "Action" in cls_name or "action" in ev or "tool_name" in ev:
        return True
    # Count assistant turns even when tool_calls leaked into plain content
    return ev.get("source") == "agent" and cls_name == "MessageEvent"


def extract_tokens_from_stats(stats: dict):
    prompt_tok = 0
    comp_tok = 0
    if not isinstance(stats, dict):
        return 0, 0

    usage_map = stats.get("usage_to_metrics", {})
    if isinstance(usage_map, dict) and usage_map:
        for _, entry in usage_map.items():
            if isinstance(entry, dict):
                acc = entry.get("accumulated_token_usage") or {}
                prompt_tok += int(acc.get("prompt_tokens", 0) or 0)
                comp_tok += int(acc.get("completion_tokens", 0) or 0)
        if prompt_tok > 0 or comp_tok > 0:
            return prompt_tok, comp_tok

    return 0, 0

    def walk(node):
        nonlocal prompt_tok, comp_tok
        if isinstance(node, dict):
            if "prompt_tokens" in node or "completion_tokens" in node:
                prompt_tok += int(node.get("prompt_tokens", 0) or 0)
                comp_tok += int(node.get("completion_tokens", 0) or 0)
            else:
                for v in node.values():
                    walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(stats)
    return prompt_tok, comp_tok


def detect_heuristic_failure(events, status, patch_bytes):
    if status == "PASS":
        return "None", ""

    if patch_bytes == 0:
        return "Empty Patch / No Edits", "No git diff produced"

    actions = []
    json_errors = []
    for idx, ev in enumerate(events):
        raw_str = json.dumps(ev)
        if "JSONDecodeError" in raw_str or "malformed" in raw_str.lower() or ("tool" in raw_str.lower() and "validation error" in raw_str.lower()):
            json_errors.append(idx)
        if is_action_event(ev):
            sig = f"{ev.get('tool_name') or ev.get('event_class')}:{str(ev.get('action', ev))[:120]}"
            actions.append((idx, sig))

    if json_errors:
        return "Malformed Tool-Call JSON", f"steps {json_errors[:5]}"

    counts = Counter(sig for _, sig in actions)
    for sig, cnt in counts.items():
        if cnt >= 3:
            repeated_steps = [idx for idx, s in actions if s == sig]
            return "Infinite Edit-Test Loop", f"steps {repeated_steps}"

    if len(actions) >= 28:
        return "Context Truncation / Max Iterations", f"steps 0-{len(events)-1}"

    return "Incorrect Fix / Assertion Failure", f"final step {max(0, len(events)-1)}"


def parse_mode(mode: str):
    mode_dir = RESULTS_DIR / mode
    meta_files = sorted(mode_dir.glob("*_meta.json"))
    rows = []

    for meta_file in meta_files:
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        instance_id = meta["instance_id"]

        test_log = mode_dir / f"{instance_id}_test.log"
        status = "FAIL"
        if test_log.exists():
            first_line = test_log.read_text(encoding="utf-8").splitlines()[0]
            if "PASS" in first_line:
                status = "PASS"

        traj_file = mode_dir / f"{instance_id}.json"
        events, stats = [], {}
        if traj_file.exists():
            try:
                events, stats = extract_events_and_stats(json.loads(traj_file.read_text(encoding="utf-8")))
            except Exception:
                events, stats = [], {}

        action_steps = [e for e in events if is_action_event(e)]
        prompt_tokens, completion_tokens = extract_tokens_from_stats(stats)

        if prompt_tokens == 0 and completion_tokens == 0 and events:
            total_chars = sum(len(json.dumps(e)) for e in events)
            prompt_tokens = int((total_chars * 0.8) / 4)
            completion_tokens = int((total_chars * 0.2) / 4)

        suggested_mode, evidence = detect_heuristic_failure(events, status, meta.get("patch_bytes", 0))

        rows.append({
            "instance_id": instance_id,
            "track": meta.get("track", ""),
            "mode": mode,
            "status": status,
            "resolved": 1 if status == "PASS" else 0,
            "steps": len(action_steps),
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "wall_clock_sec": meta.get("wall_clock_sec", 0.0),
            "auto_suggested_failure": suggested_mode,
            "evidence_steps": evidence
        })

    df = pd.DataFrame(rows)
    if df.empty:
        print(f"No results found in {mode_dir}")
        return

    print(f"\n=== Quantitative Summary ({mode.upper()}) ===")
    print(df[["instance_id", "track", "status", "steps", "total_tokens", "wall_clock_sec", "auto_suggested_failure"]].to_string(index=False))

    pass_rate = df["resolved"].mean() * 100
    mean_steps = df["steps"].mean()
    total_prompt = df["prompt_tokens"].sum()
    total_comp = df["completion_tokens"].sum()
    mean_latency = df["wall_clock_sec"].mean()

    print("\n--- Aggregate Metrics ---")
    print(f"Pass@1 (Resolve Rate): {pass_rate:.2f}% ({df['resolved'].sum()}/{len(df)})")
    print(f"Mean Steps to Completion: {mean_steps:.2f}")
    print(f"Total Prompt Tokens: {total_prompt:,}")
    print(f"Total Completion Tokens: {total_comp:,}")
    print(f"Mean Wall-Clock Latency: {mean_latency:.2f}s")

    out_csv = ROOT_DIR / "analysis" / f"metrics_{mode}.csv"
    df.to_csv(out_csv, index=False)
    print(f"Saved detailed metrics to {out_csv}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["baseline", "intervention"], required=True)
    args = parser.parse_args()
    parse_mode(args.mode)


if __name__ == "__main__":
    main()