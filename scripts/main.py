#!/usr/bin/env python3
"""
QuantumForge RAG Bot — entry point.

Usage:
  python main.py repl             # REPL interface
  python main.py api              # REST API (FastAPI)
  python main.py telegram         # Telegram bot
  python main.py <mode> --help    # Options for a mode
"""
import argparse
import sys
import subprocess


def main():
    parser = argparse.ArgumentParser(description="QuantumForge RAG Bot", add_help=False)
    parser.add_argument("mode", choices=["repl", "api", "telegram"], help="Interface mode")
    args, rest = parser.parse_known_args()
    if "-h" in rest or "--help" in rest:
        rest = ["--help"]

    script_dir = __file__.rstrip("main.py")
    script_map = {"repl": "repl_bot.py", "api": "api_bot.py", "telegram": "telegram_bot.py"}
    target = script_map[args.mode]

    cmd = [sys.executable, script_dir + target] + rest
    sys.exit(subprocess.call(cmd))


if __name__ == "__main__":
    main()
