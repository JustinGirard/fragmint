"""Run with the Hello World server already listening on 127.0.0.1:8765."""
import asyncio
from fragmint import FragmintClient


async def main():
    client = FragmintClient({"local": {
        "transport": "http", "host": "127.0.0.1", "port": 8765,
        "commands": {"hello_world": {"required_params": ["name"]}},
    }})
    try:
        print(await client.hello_world("Fragmint"))
    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(main())
