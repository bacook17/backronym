"""Replay one V1 attempt or print its next prompt. Never sends data to a provider."""

import json
import sys

from backronym import Request
from backronym.pipeline import DIRECT, EXPANDED, STAGED, advance
from backronym.review import MAX_BYTES, read_batch


if __name__ == "__main__":
    try:
        data = read_batch(sys.stdin.buffer.read(MAX_BYTES + 1))
        print(json.dumps(advance(Request(**data["request"]), data["variant"], data["replies"]),
                         ensure_ascii=False, indent=2))
    except (KeyError, TypeError, ValueError) as error:
        sys.exit(str(error))
