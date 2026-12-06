#!/usr/bin/env python3
"""Run real browser acceptance against an owned local fixture. No credentials.
Default is headless; --headed requests a graphical window; --desktop explicitly
tests native Wayland input on that owned fixture. Close only our own session.
"""
import argparse
import base64
import io
import json
from pathlib import Path
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--desktop", action="store_true")
    args = parser.parse_args()
    headed = args.headed or args.desktop
    home = Path.home()
    browser = home / ".local/bin/hermes-browser"
    desktop = home / ".local/bin/hermes-desktop"
    title = "Coneale acceptance " + uuid.uuid4().hex[:8]
    html = '''<html><head><title>''' + title + '''</title></head>
    <body style="margin:0;background:white"><div id="click" style="position:fixed;left:60px;top:60px;width:170px;height:100px;background:#00ff00">CLICK</div>
    <div id="drag" style="position:fixed;left:60px;top:220px;width:170px;height:100px;background:#ff00ff">DRAG</div>
    <div id="drop" style="position:fixed;left:400px;top:220px;width:170px;height:100px;background:#00ffff">DROP</div>
    <form method="post" style="position:fixed;left:60px;top:390px">
    <input name="test" aria-label="Test field"><button>Submit</button></form>
    <div style="height:3000px"></div><script>
    const report=x=>fetch('/event',{method:'POST',body:x});
    document.querySelector('#click').onclick=()=>report('click');
    let down=false;document.querySelector('#drag').onpointerdown=()=>{down=true;};
    document.addEventListener('pointerup',e=>{if(down){down=false;if(document.querySelector('#drop').contains(e.target))report('drag');}});
    window.addEventListener('wheel',()=>report('scroll'),{once:true});
    </script></body></html>'''

    class Handler(BaseHTTPRequestHandler):
        def reply(self, body):
            data = body.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self.reply(html)

        def do_POST(self):
            data = self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode()
            if self.path == "/event":
                self.server.events.append(data)
                self.send_response(204)
                self.end_headers()
            else:
                self.server.form = data
                self.reply("<html><title>" + title + "</title><h1>Submitted</h1></html>")

        def log_message(self, *unused):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.events = []
    server.form = None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    session = None

    def helper(exe, *parts):
        p = subprocess.run([str(exe), *parts], capture_output=True, text=True, timeout=45)
        result = json.loads(p.stdout)
        if p.returncode or result.get("ok") is not True:
            raise RuntimeError(result.get("error", "helper failed"))
        return result

    def call(action, arguments):
        return helper(browser, "call", session, action, json.dumps(arguments))

    def dcall(action, arguments):
        return helper(desktop, action, json.dumps(arguments))

    def wait_for(predicate):
        for _ in range(20):
            if predicate():
                return
            time.sleep(.15)
        raise RuntimeError("Expected fixture event did not arrive")

    def verify_jpeg(result):
        data = base64.b64decode(result["base64"], validate=True)
        assert data.startswith(b"\xff\xd8")
        return data

    try:
        options = ["--qa"] + (["--headed"] if headed else [])
        session = helper(browser, "start", *options)["session"]
        tab = call("navigate", {"url": f"http://127.0.0.1:{server.server_port}/"})["tab"]
        snapshot = call("snapshot", {"tab": tab})
        assert snapshot["title"] == title
        print("Browser navigation passed", flush=True)
        if args.desktop:
            from PIL import Image
            windows = json.loads(dcall("windows", {})["text"])["windows"]
            matches = [w["title"] for w in windows if title in (w.get("title") or "")]
            assert len(matches) == 1, "No unique owned test window"
            window = matches[0]
            dcall("focus", {"window_title": window})
            shot = dcall("screenshot", {})["image"]
            im = Image.open(io.BytesIO(verify_jpeg(shot))).convert("RGB")

            def point(color):
                # Coordinates are observed from the deliberate fixture colors, not guessed.
                points = [(x, y) for y in range(im.height) for x in range(im.width)
                          if all(abs(a - b) < 45 for a, b in zip(im.getpixel((x, y)), color))]
                assert len(points) > 100, "Fixture rectangle not visible"
                x = sum(a for a, _ in points) / len(points)
                y = sum(b for _, b in points) / len(points)
                return (round(x * shot["capture_width"] / im.width),
                        round(y * shot["capture_height"] / im.height))

            click, drag, drop = [point(c) for c in ((0,255,0),(255,0,255),(0,255,255))]
            for action, values in [
                ("click", {"x": click[0], "y": click[1]}),
                ("drag", {"start_x": drag[0], "start_y": drag[1],
                          "end_x": drop[0], "end_y": drop[1]}),
                ("scroll", {"direction": "down", "pages": 1, "x": drop[0], "y": drop[1]}),
            ]:
                dcall(action, {"window_title": window, **values})
                wait_for(lambda: action in server.events)
                print("Native", action, "passed", flush=True)
        verify_jpeg(call("screenshot", {"tab": tab}))
        # Reload the fixture, then test semantic browser actions separately.
        call("navigate", {"tab": tab, "url": f"http://127.0.0.1:{server.server_port}/"})
        snapshot = call("snapshot", {"tab": tab})
        field = next(e for e in snapshot["elements"] if e["name"] == "Test field")
        call("type", {"tab":tab, "ref":field["ref"],"snapshot":snapshot["snapshot"],"text":"coneale-qa-ok"})
        snapshot = call("snapshot", {"tab":tab})
        button = next(e for e in snapshot["elements"] if e["name"] == "Submit")
        call("click", {"tab":tab,"ref":button["ref"],"snapshot":snapshot["snapshot"]})
        wait_for(lambda: server.form == "test=coneale-qa-ok")
        assert "Submitted" in call("snapshot", {"tab":tab})["text"]
        print("Browser type/click/form and JPEG verification passed", flush=True)
    finally:
        try:
            if session:
                call("close", {})
                sock = home / ".local/share/hermes-browser/ipc" / (session + ".sock")
                wait_for(lambda: not sock.exists())
                print("Owned session closed; socket removed", flush=True)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()
