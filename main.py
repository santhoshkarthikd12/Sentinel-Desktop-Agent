"""
main.py
-------
SENTINEL entry point — launches the dashboard interface.
"""

import os
import sys

# Ensure the project root is on sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import SentinelApp


def main():
    app = SentinelApp()
    app.run()


if __name__ == "__main__":
    main()
