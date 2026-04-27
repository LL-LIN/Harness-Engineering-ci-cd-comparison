"""
Entry point for running Mini CI as a module.

Allows execution via: python -m mini_ci <command>
"""

from .cli import main

if __name__ == "__main__":
    main()
