"""Compare both Starter trees and render all pages, independent of catalog filtering.
Run with Python Playwright and its Chromium installed. No external requests.
"""
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
TREES = ("resources/starter-pack", "docs/Starter")
TIMES = (0, 1, 2, 4)
ROUNDS = 3


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def list_directory(self, path):
        self.send_error(404)


def check():
    files = [{p.relative_to(ROOT / tree).as_posix()
              for p in (ROOT / tree).glob("*/*/files/index.html")} for tree in TREES]
    if len(files[0]) != 27 or files[0] != files[1]:
        raise ValueError(f"Starter inventory differs: {[len(f) for f in files]} {files[0] ^ files[1]}")
    failures = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}/"
    count = 0
    try:
        with sync_playwright() as pw:
            # Force the same software rasterizer for all rounds. GPU compositing
            # can otherwise vary antialiasing at identical timeline positions.
            browser = pw.chromium.launch(args=["--disable-gpu", "--disable-gpu-rasterization",
                                               "--disable-accelerated-2d-canvas", "--font-render-hinting=none"])
            context = browser.new_context(viewport={"width":1920, "height":1080}, service_workers="block")
            context.route("**/*", lambda route: route.continue_()
                          if route.request.url.startswith(origin) and route.request.method == "GET"
                          else route.abort())
            context.route_web_socket("**/*", lambda ws: ws.close())
            page = context.new_page()
            page.on("pageerror", lambda e: failures.append(f"Load: {urlparse(page.url).path}: {e}"))
            for name in sorted(files[0]):
                original, published = [ROOT / tree / name for tree in TREES]
                if original.read_bytes() != published.read_bytes():
                    failures.append(f"Source differs: {name}")
                reference = {}
                for run in range(1, ROUNDS + 1):
                    for tree in TREES:
                        page.goto(origin + tree + "/" + name, timeout=15000)
                        page.wait_for_function("Boolean(window.film)", timeout=6000)
                        for t in TIMES:
                            page.evaluate("""async t => {
                              await film.ready;
                              await document.fonts.ready;
                              await film.frame(t);
                              await new Promise(resolve => requestAnimationFrame(
                                () => requestAnimationFrame(resolve)));
                            }""", t)
                            digest = sha256(page.screenshot(type="png", animations="disabled")).hexdigest()
                            count += 1
                            if reference.setdefault(t,digest) != digest:
                                failures.append(f"Frame differs: {tree}/{name}, t={t}s, run={run}")
                print(f"{name}: checked {count} frames so far, {len(failures)} differences", flush=True)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    if failures:
        raise AssertionError("\n".join(failures))
    print(f"PASS: {len(files[0])} pairs, {count} lossless frames")


if __name__ == "__main__":
    check()
