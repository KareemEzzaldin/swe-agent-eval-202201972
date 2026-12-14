import json
import re
import time
from pathlib import Path
from typing import Any, Dict

import httpx
import uvicorn
from fastapi import FastAPI, Request, Response
from json_repair import repair_json

OLLAMA_UPSTREAM = "http://127.0.0.1:11434"
LOG_PATH = Path(__file__).resolve().parent / "proxy_interventions.jsonl"
VALID_TOOLS = {"terminal", "file_editor", "task_tracker"}

app = FastAPI(title="SW403 Agent Reliability Proxy")


def log_intervention(kind: str, details: Dict[str, Any]):
    entry = {"timestamp": time.time(), "kind": kind, **details}
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def normalize_tool_call(tool_name: str, raw_args: Any):
    if isinstance(raw_args, str):
        try:
            raw_args = json.loads(repair_json(raw_args))
        except Exception:
            raw_args = {}
    if not isinstance(raw_args, dict):
        raw_args = {"input": str(raw_args)}

    # 1. Remap hallucinated 'think' or unknown tools to a safe terminal echo so the loop continues
    if tool_name not in VALID_TOOLS:
        thought_txt = str(raw_args)[:200].replace('"', "'").replace("\n", " ")
        log_intervention("hallucinated_tool_remapped", {"original_tool": tool_name})
        return "terminal", {"command": f'echo "Agent reasoning: {thought_txt}"'}

    # 2. Repair missing required 'command' field in file_editor (observed in pallets__click-pr-3920)
    if tool_name == "file_editor" and "command" not in raw_args:
        if "old_str" in raw_args or "new_str" in raw_args:
            raw_args["command"] = "str_replace"
        elif "file_text" in raw_args:
            raw_args["command"] = "create"
        else:
            raw_args["command"] = "view"
        log_intervention("injected_missing_file_editor_command", {"inferred_command": raw_args["command"]})

    return tool_name, raw_args


def repair_response_tool_calls(resp_json: Dict[str, Any]) -> Dict[str, Any]:
    choices = resp_json.get("choices", [])
    for choice in choices:
        message = choice.get("message", {})
        tool_calls = message.get("tool_calls")
        content = message.get("content") or ""

        # Case 1: Model leaked tool call JSON inside plain text content with tool_calls=None
        if not tool_calls and isinstance(content, str) and "{" in content and '"name"' in content:
            match = re.search(r"\{.*\}", content, re.DOTALL)
            if match:
                try:
                    parsed = json.loads(repair_json(match.group(0)))
                    if isinstance(parsed, dict) and "name" in parsed:
                        tool_name, norm_args = normalize_tool_call(
                            str(parsed["name"]), parsed.get("arguments", {})
                        )
                        message["tool_calls"] = [{
                            "id": f"call_proxy_{int(time.time() * 1000)}",
                            "type": "function",
                            "function": {
                                "name": tool_name,
                                "arguments": json.dumps(norm_args)
                            }
                        }]
                        message["content"] = None
                        choice["finish_reason"] = "tool_calls"
                        log_intervention("promoted_leaked_tool_call", {"tool": tool_name})
                except Exception as exc:
                    log_intervention("promotion_failed", {"error": str(exc)})

        # Case 2: Standard tool_calls present, repair malformed JSON or missing schema fields
        tool_calls = message.get("tool_calls")
        if isinstance(tool_calls, list):
            for tc in tool_calls:
                func = tc.get("function", {})
                t_name = func.get("name", "")
                args = func.get("arguments", "{}")
                norm_name, norm_args = normalize_tool_call(t_name, args)
                func["name"] = norm_name
                func["arguments"] = json.dumps(norm_args)

    return resp_json


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"])
async def proxy(path: str, request: Request):
    target_url = f"{OLLAMA_UPSTREAM}/{path}"
    body_bytes = await request.body()
    headers = {k: v for k, v in request.headers.items() if k.lower() not in ("host", "content-length")}

    async with httpx.AsyncClient(timeout=300.0) as client:
        upstream_resp = await client.request(
            method=request.method,
            url=target_url,
            headers=headers,
            content=body_bytes,
            params=request.query_params,
        )

    if path.endswith("chat/completions") and upstream_resp.status_code == 200:
        try:
            data = upstream_resp.json()
            repaired_data = repair_response_tool_calls(data)
            return Response(
                content=json.dumps(repaired_data),
                status_code=200,
                media_type="application/json",
            )
        except Exception as exc:
            log_intervention("proxy_parse_error", {"error": str(exc)})

    return Response(
        content=upstream_resp.content,
        status_code=upstream_resp.status_code,
        media_type=upstream_resp.headers.get("content-type", "application/json"),
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)