import json
import re
from pathlib import Path
import requests

CANDIDATE_REPOS = [
    "pallets/click",
    "Delgan/loguru",
    "jd/tenacity",
    "Textualize/rich",
]
MIN_MERGED_DATE = "2026-06-14T00:00:00Z"
TARGET_COUNT = 4

OUTPUT_PATH = Path(__file__).parent / "live_repo_manifest.json"
HEADERS = {
    "Accept": "application/vnd.github.v3+json",
    "User-Agent": "SW403-Eval-Harness-202201972",
}


def is_test_file(filepath: str) -> bool:
    p = filepath.lower()
    name = p.split("/")[-1]
    return (
        "tests/" in p
        or p.startswith("tests/")
        or name.startswith("test_")
        or name.endswith("_test.py")
    )


def parse_pr_patch(full_patch: str):
    chunks = re.split(r"(?=^diff --git )", full_patch, flags=re.MULTILINE)
    test_chunks = []
    test_files = []
    src_py_files = []

    for chunk in chunks:
        if not chunk.strip():
            continue
        m = re.search(r"^diff --git a/(.+?) b/(.+?)$", chunk, flags=re.MULTILINE)
        if not m:
            continue
        b_path = m.group(2).strip()
        if is_test_file(b_path) and b_path.endswith(".py"):
            test_chunks.append(chunk.rstrip("\n"))
            if b_path not in test_files:
                test_files.append(b_path)
        elif b_path.endswith(".py"):
            src_py_files.append(b_path)

    test_patch = "\n".join(test_chunks) + ("\n" if test_chunks else "")
    return src_py_files, test_patch, test_files


def fetch_problem_statement(repo: str, pr_data: dict) -> str:
    title = (pr_data.get("title") or "").strip()
    body = (pr_data.get("body") or "").strip()
    match = re.search(
        r"(?:fixes|closes|resolves)\s+#(\d+)",
        f"{title}\n{body}",
        flags=re.IGNORECASE,
    )
    if match:
        issue_num = match.group(1)
        resp = requests.get(
            f"https://api.github.com/repos/{repo}/issues/{issue_num}",
            headers=HEADERS,
            timeout=20,
        )
        if resp.status_code == 200:
            issue = resp.json()
            iss_title = (issue.get("title") or "").strip()
            iss_body = (issue.get("body") or "").strip()
            if iss_body:
                return f"{iss_title}\n\n{iss_body}".strip()
    return f"{title}\n\n{body}".strip()


def collect_from_repo(repo: str):
    repo_resp = requests.get(
        f"https://api.github.com/repos/{repo}", headers=HEADERS, timeout=20
    )
    if repo_resp.status_code != 200:
        return None, []
    stars = repo_resp.json().get("stargazers_count", 0)
    if stars < 500:
        return None, []

    prs_resp = requests.get(
        f"https://api.github.com/repos/{repo}/pulls",
        params={"state": "closed", "sort": "updated", "direction": "desc", "per_page": 60},
        headers=HEADERS,
        timeout=20,
    )
    if prs_resp.status_code != 200:
        return None, []

    merged_recent = [
        pr
        for pr in prs_resp.json()
        if pr.get("merged_at") and pr["merged_at"] >= MIN_MERGED_DATE
    ]
    # Prioritize bug-fix PRs first
    merged_recent.sort(
        key=lambda p: (
            0
            if any(
                k in f"{p.get('title', '')} {p.get('body', '')}".lower()
                for k in ("fix", "bug", "error", "issue", "crash", "regress")
            )
            else 1
        )
    )

    instances = []
    for pr in merged_recent:
        if len(instances) >= TARGET_COUNT:
            break
        pr_num = pr["number"]
        patch_resp = requests.get(
            f"https://github.com/{repo}/pull/{pr_num}.patch",
            allow_redirects=True,
            timeout=20,
        )
        if patch_resp.status_code != 200:
            continue

        src_files, test_patch, test_files = parse_pr_patch(patch_resp.text)
        if not src_files or not test_patch:
            continue

        inst_id = f"{repo.replace('/', '__')}-pr-{pr_num}"
        instances.append(
            {
                "instance_id": inst_id,
                "track": "real_world",
                "repo": repo,
                "repo_url": f"https://github.com/{repo}.git",
                "pr_url": f"https://github.com/{repo}/pull/{pr_num}",
                "merged_at": pr["merged_at"],
                "base_commit": pr["base"]["sha"],
                "problem_statement": fetch_problem_statement(repo, pr),
                "test_patch": test_patch,
                "test_command": f"pytest {' '.join(test_files)}",
            }
        )
        print(f"  [+] Selected {inst_id} | merged={pr['merged_at'][:10]} | tests={test_files}")

    return stars, instances


def main():
    for repo in CANDIDATE_REPOS:
        print(f"Checking {repo}...")
        stars, instances = collect_from_repo(repo)
        if len(instances) == TARGET_COUNT:
            manifest = {
                "repo_name": repo,
                "repo_url": f"https://github.com/{repo}.git",
                "stars": stars,
                "test_command": "pytest",
                "instances": instances,
            }
            OUTPUT_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            print(f"\nDone! Saved {TARGET_COUNT} PRs from {repo} ({stars} stars) to {OUTPUT_PATH}")
            return

    raise RuntimeError("Could not find 4 matching PRs across candidate repos. Check internet connection.")


if __name__ == "__main__":
    main()