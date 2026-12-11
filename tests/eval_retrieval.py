"""Retrieval quality check (needs the embedding model; not part of pytest).

    python tests/eval_retrieval.py                              # current settings
    python tests/eval_retrieval.py --rerank Xenova/ms-marco-MiniLM-L-6-v2
    python tests/eval_retrieval.py --model sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2

A question counts as a hit when one of the expected sections is in the top k results.
Questions with no expected section (not covered by the document) are only listed.
Each model is downloaded on its first run; embeddings are then cached on disk."""
import argparse, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import rag

CASES = Path(__file__).with_name("retrieval_cases.json")


def number(title):
    return title.split(" ")[0].rstrip(".")


def evaluate(kb, cases, field, k=3):
    hits1 = hitsk = rr = counted = 0
    misses = []
    for case in cases:
        if not case["expect"] or field not in case:
            continue
        counted += 1
        found = [number(t) for t, _ in kb.search(case[field], k=k)]
        rank = next((r for r, n in enumerate(found, 1) if n in case["expect"]), None)
        hits1 += rank == 1
        hitsk += rank is not None
        rr += 1 / rank if rank else 0
        if rank != 1:
            misses.append((case[field], case["expect"], found))
    return {"n": counted, "hit@1": hits1 / counted, f"hit@{k}": hitsk / counted, "mrr": rr / counted}, misses


def report(name, kb, cases):
    for field, label in (("q", "English query"), ("ar", "Arabic query (no translation)")):
        scores, misses = evaluate(kb, cases, field)
        print(f"{name:<34} {label:<30} " + "  ".join(
            f"{key}={value:.2f}" if key != "n" else f"n={value}" for key, value in scores.items()))
        if field == "q" or ARGS.verbose:
            for question, expected, found in misses:
                print(f"    miss: {question!r} expected {expected} got {found}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", help="embedding model (default: EMBED_MODEL or bge-small-en)")
    parser.add_argument("--rerank", help="also run with this reranker, e.g. Xenova/ms-marco-MiniLM-L-6-v2")
    parser.add_argument("--verbose", action="store_true", help="list the Arabic misses too")
    ARGS = parser.parse_args()
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    base = rag.KnowledgeBase(model=ARGS.model, rerank="")
    report(f"{base.model}", base, cases)
    if ARGS.rerank:
        report(f"  + rerank {ARGS.rerank.split('/')[-1]}", rag.KnowledgeBase(model=ARGS.model, rerank=ARGS.rerank), cases)
    print("\nNot covered by the document (top 3 returned anyway):")
    for case in cases:
        if not case["expect"]:
            print(f"  {case['q']!r} ->", [number(t) for t, _ in base.search(case["q"])])