"""VIJAY — CLI entry point."""

import argparse
import sys

from vijay import FULL_FORM, TAGLINE


def print_banner():
    print()
    print("  //////////////////////////////////////////////////")
    print("  //  VIJAY  --  Voice Integrated Joint AI       //")
    print("  //              Artificial Yantra               //")
    print("  ////////////////////////////////////////////////")
    print("  //  VIJAY = " + FULL_FORM)
    print("  //  " + TAGLINE)
    print("  ////////////////////////////////////////////////")
    print("  //  Wake word:  \"Hey Vijay\"")
    print("  //  Commands:   apps | search | system | music")
    print("  //              whatsapp | web | weather | news")
    print("  //              stocks | calculator | monitor")
    print("  //              clipboard | files | calendar")
    print("  ////////////////////////////////////////////////")
    print()


def main():
    parser = argparse.ArgumentParser(
        description="VIJAY -- Voice Integrated Joint AI Yantra"
    )
    parser.add_argument(
        "--text", action="store_true", help="Text-only mode (no microphone)"
    )
    parser.add_argument(
        "--no-wake", action="store_true", help="Disable wake word"
    )
    parser.add_argument(
        "--server", action="store_true", help="Start HTTP server mode"
    )
    parser.add_argument(
        "--port", type=int, default=8000, help="HTTP server port (default: 8000)"
    )
    parser.add_argument(
        "command", nargs="*", help="Single command to execute (text mode)"
    )
    args = parser.parse_args()

    if args.server:
        from vijay.server import create_app
        print_banner()
        create_app(host="0.0.0.0", port=args.port)
        return

    print_banner()

    if args.command:
        from vijay.core.router import route_multi
        from vijay.core.context import get_context
        result = route_multi(" ".join(args.command), {"history": get_context().recent()})
        print("\n  -> " + str(result) + "\n")
        return

    if args.text:
        from vijay.core.router import route_multi
        from vijay.core.context import get_context
        print("  VIJAY text mode. Type commands or 'quit' to exit.\n")
        while True:
            try:
                cmd = input("  > ").strip()
                if not cmd or cmd.lower() in ("quit", "exit", "bye"):
                    break
                context = {"history": get_context().recent()}
                result = route_multi(cmd, context)
                print(f"  -> {result}\n")
            except (EOFError, KeyboardInterrupt):
                break
        print("\n  Bye!\n")
        return

    from vijay.voice.pipeline import VoicePipeline
    from vijay.config import get_config

    config = get_config()
    pipeline = VoicePipeline(config=config)
    if not args.no_wake:
        pipeline.wake.start()
    pipeline.start()
    print("  Voice mode active. Say \"Hey VIJAY\" + command.")
    print("  Press Ctrl+C to exit.\n")
    try:
        while True:
            import time
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n")
    finally:
        pipeline.stop()


if __name__ == "__main__":
    main()
