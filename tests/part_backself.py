"""Updates without anybody opening the Store: the recovery stick, and Homebrew itself. See part_background.py."""
import part_background


def run(certs):
    part_background.run(certs, "backself")
