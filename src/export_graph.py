"""Draw the agent loop:  python src/export_graph.py
Writes outputs/agent_graph.mmd (text, offline) and outputs/agent_graph.png (needs internet)."""
from pathlib import Path
from dotenv import load_dotenv
from agent import build_agent

ROOT = Path(__file__).resolve().parent.parent


def main():
    load_dotenv(ROOT / ".env")
    graph = build_agent().get_graph()
    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    (out / "agent_graph.mmd").write_text(graph.draw_mermaid(), encoding="utf-8")
    try:
        (out / "agent_graph.png").write_bytes(graph.draw_mermaid_png())
        print("Saved outputs/agent_graph.png and outputs/agent_graph.mmd")
    except Exception as e:
        print(f"Saved outputs/agent_graph.mmd only ({type(e).__name__}). "
              "The PNG needs internet; you can also open the .mmd file at https://mermaid.live")


if __name__ == "__main__":
    main()