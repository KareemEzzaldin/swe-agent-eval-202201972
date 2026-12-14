import argparse
import json
from pathlib import Path

from openhands.sdk import Agent, Conversation, LLM
from openhands.tools import get_default_tools


def serialize_obj(obj):
    if obj is None:
        return None
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if hasattr(obj, "dict"):
        return obj.dict()
    if isinstance(obj, dict):
        return {str(k): serialize_obj(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [serialize_obj(x) for x in obj]
    return str(obj)


def main():
    parser = argparse.ArgumentParser(description="Headless OpenHands SDK Runner")
    parser.add_argument("--prompt-file", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--max-iterations", type=int, default=30)
    parser.add_argument("--output-traj", required=True)
    args = parser.parse_args()

    prompt = Path(args.prompt_file).read_text(encoding="utf-8")
    events_log = []

    def on_event(event):
        try:
            serialized = serialize_obj(event)
            if isinstance(serialized, dict):
                serialized.setdefault("event_class", type(event).__name__)
                events_log.append(serialized)
            else:
                events_log.append({
                    "event_class": type(event).__name__,
                    "raw": str(serialized)
                })
        except Exception as exc:
            events_log.append({
                "event_class": type(event).__name__,
                "serialization_error": str(exc),
                "raw": str(event)
            })

    llm = LLM(
        model=args.model,
        api_key="ollama",
        base_url=args.base_url,
        temperature=0.0,
        top_p=1.0,
        seed=202201972,
        reasoning_effort=None,
        native_tool_calling=True,
    )

    tools = get_default_tools(enable_browser=False, enable_sub_agents=False)
    agent = Agent(llm=llm, tools=tools)

    conversation = Conversation(
        agent=agent,
        workspace="/workspace",
        callbacks=[on_event],
        max_iteration_per_run=args.max_iterations,
        stuck_detection=True,
        visualizer=None,
    )

    stats_data = {}
    try:
        conversation.send_message(prompt)
        conversation.run()
    finally:
        try:
            stats_data = serialize_obj(conversation.conversation_stats)
        except Exception as exc:
            stats_data = {"error": str(exc)}

        out_path = Path(args.output_traj)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "model": args.model,
            "base_url": args.base_url,
            "max_iterations": args.max_iterations,
            "stats": stats_data,
            "events": events_log,
        }
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        try:
            conversation.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()