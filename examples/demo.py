"""VIJAV demo — showcases capabilities in text mode."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vijay.core.engine import get_engine


def demo():
    engine = get_engine()

    queries = [
        "hello",
        "what time is it",
        "system info",
        "what is the weather in London",
        "search for python programming language",
        "what is the stock price of AAPL",
        "translate hello to spanish",
        "generate a 16 character password",
        "tell me a joke",
        "calculator 2 + 2",
        "note remember to buy milk",
        "list notes",
        "how much is 150 euros in dollars",
    ]

    print("=" * 50)
    print("VIJAV Voice Assistant — Demo")
    print("=" * 50)

    for query in queries:
        print(f"\n>>> {query}")
        try:
            response = engine.process(query)
            print(f"   {response}")
        except Exception as e:
            print(f"   [ERROR] {e}")

    print("\n" + "=" * 50)
    print("Demo complete. Run with --voice for speech input.")
    print("=" * 50)


if __name__ == "__main__":
    demo()
