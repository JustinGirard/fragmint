#!/usr/bin/env python3
"""Run browser examples in a real Chromium process with ephemeral HTTP servers.
Precondition: TypeScript build complete, `pip install playwright` and `playwright install chromium`.
"""
from __future__ import annotations
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def serve(directory: Path):
    handler = partial(SimpleHTTPRequestHandler, directory=str(directory))
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}/examples/'
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def main() -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            for folder in ('javascript', 'typescript'):
                with serve(ROOT / folder) as url:
                    page = browser.new_page()
                    errors = []
                    page.on('pageerror', lambda err: errors.append(str(err)))
                    page.goto(url, wait_until='networkidle')
                    page.locator('#result').filter(has_text='Hello, Fragmint!').wait_for(timeout=10000)
                    result = page.locator('#result').inner_text()
                    assert result == 'Hello, Fragmint!', (folder, result, errors)
                    assert not errors, (folder, errors)
                    page.close()
                    print(f'{folder}: browser PASS — {result}')
        finally:
            browser.close()


if __name__ == '__main__':
    main()
