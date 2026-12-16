"""Run the frozen dependency check before main.py can initialize user data."""
import sys

if len(sys.argv) == 3 and sys.argv[1] == "--self-check":
    from release_tools.smoke_check import run
    raise SystemExit(run(sys.argv[2]))
