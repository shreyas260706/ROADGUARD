"""Headless Google Chrome CDP verifier and screenshot generator for ROADGUARD AI."""

from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

import websockets

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CHROME_BIN = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


class _CDPClient:
    def __init__(self, ws_url: str) -> None:
        self.ws_url = ws_url
        self._msg_id = 0

    async def __aenter__(self):
        self.ws = await websockets.connect(self.ws_url, max_size=50 * 1024 * 1024)
        return self

    async def __aexit__(self, *args):
        await self.ws.close()

    async def call(self, method: str, params: dict | None = None) -> dict:
        self._msg_id += 1
        mid = self._msg_id
        payload = {"id": mid, "method": method, "params": params or {}}
        await self.ws.send(json.dumps(payload))
        while True:
            raw = await self.ws.recv()
            msg = json.loads(raw)
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"CDP error on {method}: {msg['error']}")
                return msg.get("result", {})


async def _eval_js(cdp: _CDPClient, expr: str):
    res = await cdp.call(
        "Runtime.evaluate",
        {"expression": expr, "returnByValue": True, "awaitPromise": True},
    )
    return res.get("result", {}).get("value")


async def _capture_all(base_url: str, out_dir: Path, debug_port: int, sample_img: Path | None) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    targets_url = f"http://127.0.0.1:{debug_port}/json/list"
    ws_url = None
    for _ in range(30):
        try:
            with urllib.request.urlopen(targets_url, timeout=2) as resp:
                pages = json.loads(resp.read().decode("utf-8"))
                page_targets = [p for p in pages if p.get("type") == "page"]
                if page_targets:
                    ws_url = page_targets[0]["webSocketDebuggerUrl"]
                    break
        except Exception:
            await asyncio.sleep(0.3)

    if not ws_url:
        raise RuntimeError("Could not attach to Chrome CDP target.")

    routes = [
        ("/", "01_home.png", 4.5),
        ("/Detection", "02_detection.png", 4.5),
        ("/Dashboard", "03_dashboard.png", 5.5),
        ("/Damage_Map", "04_damage_map.png", 6.5),
        ("/Condition_Assessment", "05_condition_assessment.png", 4.5),
        ("/Reports_History", "06_reports_history.png", 4.5),
    ]

    errors: list[str] = []
    async with _CDPClient(ws_url) as cdp:
        await cdp.call("Page.enable")
        await cdp.call("DOM.enable")
        await cdp.call("Runtime.enable")
        await cdp.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": 1440, "height": 960, "deviceScaleFactor": 1, "mobile": False},
        )

        for route, filename, wait_sec in routes:
            target_url = f"{base_url.rstrip('/')}{route}"
            await cdp.call("Page.navigate", {"url": target_url})
            await asyncio.sleep(wait_sec)

            # Poll briefly until Streamlit hero or container appears and status widget clears
            for _ in range(20):
                state = await _eval_js(
                    cdp,
                    """(() => {
                        const hero = document.querySelector('.rg-hero');
                        const running = document.querySelector('[data-testid="stStatusWidget"]');
                        const exc = document.querySelector('[data-testid="stException"]');
                        const text = document.body ? document.body.innerText : '';
                        return {
                            hasHero: !!hero,
                            isRunning: !!(running && running.innerText && running.innerText.trim().length > 0),
                            hasExc: !!exc,
                            excText: exc ? exc.innerText : '',
                            hasTraceback: text.includes('Traceback (most recent call last)')
                        };
                    })()""",
                )
                if state and state.get("hasHero") and not state.get("isRunning"):
                    break
                await asyncio.sleep(0.5)

            # Extra beat for Plotly / Folium async canvas or iframe tiles
            await asyncio.sleep(2.0)

            # If we are on /Detection and have a sample image, upload & run detection so screenshot shows live results!
            if route == "/Detection" and sample_img and sample_img.exists():
                doc = await cdp.call("DOM.getDocument", {"depth": -1})
                node = await cdp.call(
                    "DOM.querySelector",
                    {"nodeId": doc["root"]["nodeId"], "selector": 'input[type="file"]'},
                )
                if node.get("nodeId"):
                    await cdp.call(
                        "DOM.setFileInputFiles",
                        {"nodeId": node["nodeId"], "files": [str(sample_img.resolve())]},
                    )
                    await asyncio.sleep(2.5)
                    # Click Run Road Damage Detection button
                    clicked = await _eval_js(
                        cdp,
                        """(() => {
                            const btns = Array.from(document.querySelectorAll('button'));
                            const target = btns.find(b => b.innerText && b.innerText.includes('Run Road Damage Detection'));
                            if (target) { target.click(); return true; }
                            return false;
                        })()""",
                    )
                    if clicked:
                        for _ in range(30):
                            done = await _eval_js(
                                cdp,
                                """document.body.innerText.includes('Download Annotated Image (PNG)')""",
                            )
                            if done:
                                break
                            await asyncio.sleep(0.5)
                        await asyncio.sleep(1.5)

            final_check = await _eval_js(
                cdp,
                """(() => {
                    const exc = document.querySelector('[data-testid="stException"]');
                    const text = document.body ? document.body.innerText : '';
                    return {
                        title: document.title,
                        hasHero: !!document.querySelector('.rg-hero'),
                        hasExc: !!exc,
                        excText: exc ? exc.innerText : '',
                        hasTraceback: text.includes('Traceback (most recent call last)'),
                        lenText: text.length
                    };
                })()""",
            )
            print(f"[{route}] title={final_check.get('title')} hero={final_check.get('hasHero')} chars={final_check.get('lenText')}")
            if final_check.get("hasExc") or final_check.get("hasTraceback") or not final_check.get("hasHero"):
                errors.append(f"{route}: UI check failed -> {final_check}")

            shot = await cdp.call("Page.captureScreenshot", {"format": "png", "fromSurface": True})
            (out_dir / filename).write_bytes(base64.b64decode(shot["data"]))

    return errors


def main() -> None:
    if not CHROME_BIN.exists():
        raise FileNotFoundError(f"Google Chrome binary not found at {CHROME_BIN}")

    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501"
    out_dir = PROJECT_ROOT / "docs" / "screenshots"
    sample_candidates = sorted((PROJECT_ROOT / "data" / "sample_inputs").glob("*.jpg"))
    sample_img = next((p for p in sample_candidates if "exif" in p.name.lower()), sample_candidates[0] if sample_candidates else None)

    debug_port = 9223
    user_data_dir = Path(tempfile.mkdtemp(prefix="rg_chrome_"))
    proc = subprocess.Popen(
        [
            str(CHROME_BIN),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            f"--remote-debugging-port={debug_port}",
            f"--user-data-dir={user_data_dir}",
            "--window-size=1440,960",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(1.5)
        errors = asyncio.run(_capture_all(base_url, out_dir, debug_port, sample_img))
        if errors:
            for err in errors:
                print("ERROR:", err)
            sys.exit(1)
        print(f"All 6 pages verified and saved to {out_dir}")
    finally:
        proc.terminate()
        proc.wait(timeout=5)
        shutil.rmtree(user_data_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
