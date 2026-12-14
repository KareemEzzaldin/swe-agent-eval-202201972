import json
import random
from pathlib import Path
from datasets import load_dataset

UNIVERSITY_ID = 202201972
NUM_SAMPLES = 4
DATASET_NAME = "princeton-nlp/SWE-bench_Lite"
SPLIT = "test"
OUTPUT_PATH = Path(__file__).parent / "assigned_instances.json"


def main():
    print(f"Loading {DATASET_NAME} ({SPLIT})...")
    dataset = load_dataset(DATASET_NAME, split=SPLIT)

    # Sort deterministically by instance_id before sampling
    records = sorted(list(dataset), key=lambda x: x["instance_id"])

    rng = random.Random(UNIVERSITY_ID)
    sampled = rng.sample(records, NUM_SAMPLES)

    formatted_instances = []
    for item in sampled:
        formatted_instances.append({
            "instance_id": item["instance_id"],
            "track": "benchmark",
            "repo": item["repo"],
            "repo_url": f"https://github.com/{item['repo']}.git",
            "base_commit": item["base_commit"],
            "version": item.get("version", ""),
            "problem_statement": item["problem_statement"],
            "test_patch": item["test_patch"],
            "test_command": "pytest",
            "fail_to_pass": item.get("FAIL_TO_PASS", ""),
            "pass_to_pass": item.get("PASS_TO_PASS", "")
        })

    OUTPUT_PATH.write_text(json.dumps(formatted_instances, indent=2), encoding="utf-8")
    print(f"Saved {len(formatted_instances)} deterministic instances to {OUTPUT_PATH}:")
    for inst in formatted_instances:
        print(f"  - {inst['instance_id']} ({inst['repo']} @ {inst['base_commit'][:8]})")


if __name__ == "__main__":
    main()