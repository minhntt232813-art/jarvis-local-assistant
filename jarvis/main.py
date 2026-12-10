"""JARVIS CLI entry point."""
import sys
import argparse
from jarvis.core.orchestrator import Orchestrator

def main():
    parser = argparse.ArgumentParser(description="JARVIS MVP CLI")
    parser.add_argument("--task", "-t", type=str, help="Task description")
    parser.add_argument("--interactive", "-i", action="store_true", help="Interactive mode")
    args = parser.parse_args()

    orchestrator = Orchestrator()

    if args.interactive or not args.task:
        print("=" * 50)
        print("  JARVIS MVP v0.1")
        print("=" * 50)
        print("Type 'exit' or 'quit' to stop.\n")
        while True:
            try:
                task = input(">>> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nGoodbye.")
                break
            if task.lower() in ("exit", "quit", "q"):
                print("Goodbye.")
                break
            if not task:
                continue
            result = orchestrator.run_task(task)
            print("\n--- RESULT ---")
            print(result["result"])
            print(f"Success: {result['success']} | Steps: {result['steps_taken']} | Time: {result['elapsed_seconds']}s")
            print("--------------\n")
    else:
        result = orchestrator.run_task(args.task)
        print(result["result"])
        print(f"\nSuccess: {result['success']} | Steps: {result['steps_taken']} | Time: {result['elapsed_seconds']}s")

if __name__ == "__main__":
    main()
