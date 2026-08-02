"""
Quick sanity check that the Anthropic SDK can reach the API with your key.

Reads ANTHROPIC_API_KEY from the backend's .env (or the shell environment).
Run from the backend/ directory:

    python scripts/test_anthropic.py [model-name]
"""
import os
import sys

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv(override=True)


def main() -> int:
    api_key = os.environ.get("ANTHROPIC_API_KEY")

    if not api_key:
        print("ERROR: set ANTHROPIC_API_KEY", file=sys.stderr)
        return 1

    model = sys.argv[1] if len(sys.argv) > 1 else "claude-haiku-4-5"

    print(f"model    = {model}")
    print("sending: ping")

    client = Anthropic(api_key=api_key)

    msg = client.messages.create(
        model=model,
        max_tokens=128,
        temperature=0.7,
        messages=[{"role": "user", "content": "ping"}],
    )

    text = msg.content[0].text if msg.content else "<empty>"
    print(f"reply    = {text}")
    print(f"usage    = in={msg.usage.input_tokens} out={msg.usage.output_tokens}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
