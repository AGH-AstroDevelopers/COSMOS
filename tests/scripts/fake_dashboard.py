"""Fake dashboard for manual tests: connects to the telemetry server and prints what it receives."""
import asyncio
import json
import websockets

URL = "ws://localhost:8082/ws/connect"  # dashboard port + endpoint of the telemetry server


async def main() -> None:
    async with websockets.connect(URL) as ws:
        print(f"Connected to {URL}. Waiting for messages (Ctrl+C to stop)...")
        async for text in ws:
            message = json.loads(text)
            print(f"--- message from source '{message['source']}'")
            for key, entry in message["data"].items():
                print(f"{key:22} {entry['value']!s:>10} {entry['unit']:4} [{entry['status']}]")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Stopped")