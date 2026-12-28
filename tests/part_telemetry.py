"""The report about the hardware: only what is shown, only after a yes, once for each version, and never the VIN."""
from harness import *

VIN = "YV1ZZTEST" + "K" + "T1234567"
posts, answer_with = [], [200]


def do_post(self):
    body = self.rfile.read(int(self.headers["Content-Length"])).decode()
    posts.append((self.path, body, self.headers.get("Content-Type"), str(self.headers)))
    code = answer_with[0]
    self.send_response(code)
    if code == 302:
        self.send_header("Location", "/elsewhere")
    text = b'{"do": "something"}'
    self.send_header("Content-Length", str(len(text)))
    self.end_headers()
    self.wfile.write(text)


def on_unit(root):
    """the car's own service on an emulated unit: its address is the one it was built with"""
    if UNIT == "3.2":
        open(os.path.join(root, "board"), "w").write("5 0x00010000")
    svc = start_service(root)
    try:
        t = state()["telemetry"]
        if t is None:
            check("telemetry: this build has none, and says so", not api("/api/telemetry/look", post=True)["ok"] and not api("/api/telemetry?on=1", post=True)["ok"])
            return
        api("/api/telemetry/look", post=True)
        end = time.time() + 30
        while not t["report"] and time.time() < end:
            time.sleep(0.2)
            t = state()["telemetry"]
        r = json.loads(t["report"])
        check("telemetry: the unit's own functions are asked, each for its own", list(r["car"].values()) == list(range(21, 31)) + [2019], r["car"])
        check("telemetry: IHU, graphics and processor", r["unit"]["ihu"] == UNIT and r["hardware"]["gpu"] == {"3.0": "SGX", "3.2": "RGX"}[UNIT] and r["hardware"]["cores"] == 4 and
              r["unit"]["windows_ce"] == "7.0.2864" and r["hardware"]["ram_mb"] == 1024, r)
        out = open(os.path.join(WORK, "service.out"), encoding="utf-8", errors="replace").read()
        check("telemetry: the copy of the VIN is wiped before anything else", "the VIN was wiped" in out and "THE VIN IS STILL THERE" not in out)
        check("telemetry: the VIN is in no log and no file", not leaks(root), leaks(root))
    finally:
        svc.terminate(); svc.wait()


def leaks(root):
    bad = [f for d, _, fs in os.walk(root) for f in fs if f != "car" and VIN[:9].encode() in open(os.path.join(d, f), "rb").read()]
    return bad + (["service.out"] if VIN[:9].encode() in open(os.path.join(WORK, "service.out"), "rb").read() else [])


def run(certs):
    if UNIT:
        return on_unit(make_unit("unit", certs)[0])
    Handler.do_POST = do_post
    web = os.path.join(WORK, "web")
    os.makedirs(web)
    open(os.path.join(web, "spappstore.json"), "w").write('{"format": 1, "name": "Test", "apps": []}')
    serve_repo(web, WEB_PORT, certs)
    there = "https://localhost:%d/v1/report" % WEB_PORT
    running = []

    def begin(root, *options):
        running.append(start_service(root, *(options or ("--telemetry", there))))
        return state()

    def end():
        svc = running.pop()
        svc.terminate(); svc.wait()

    def told():
        return api("/api/state")["telemetry"]

    def until(what, limit=15):
        stop = time.time() + limit
        while not what(told()) and time.time() < stop:
            time.sleep(0.05)
        return told()

    def refresh():
        job("/api/refresh")
        time.sleep(0.7)                                     # what is sent goes out right after it

    def unit(name, car="4 12 1 2 3 2 1 2 1 1 K"):
        root, app = make_unit(name, certs)
        os.makedirs(os.path.join(root, "Windows"), exist_ok=True)
        open(os.path.join(root, "Windows", "DDI_RGX.dll"), "w").close()
        open(os.path.join(root, "board"), "w").write("5 0x00010000")
        open(os.path.join(root, "car"), "w").write(car)
        open(os.path.join(app, "default-repos.txt"), "w").write("https://localhost:%d/spappstore.json\n" % WEB_PORT)
        return root, os.path.join(root, "HDD3", "Qt", "0x000000C1", "data")

    try:
        root, data = unit("none")
        s = begin(root, "--quick")
        check("telemetry: a build without an address has none", s["telemetry"] is None and not api("/api/telemetry?on=1", post=True)["ok"] and not os.path.exists(os.path.join(data, "telemetry")))
        end()

        root, data = unit("asked")
        t = begin(root)["telemetry"]
        refresh()
        check("telemetry: before the question nothing is sent, and nothing is read", t["asked"] is False and t["on"] is False and posts == [] and told()["report"] == "", (t, posts))
        api("/api/telemetry/look", post=True)
        report = until(lambda t: t["report"])["report"]
        r = json.loads(report)
        check("telemetry: looking at it sends nothing", posts == [] and told()["asked"] is False)
        check("telemetry: all of it, and nothing else", r["unit"]["ihu"] == "3.2" and r["unit"]["ihu_from"] == "detected" and r["unit"]["board_revision"] == 5 and r["hardware"]["gpu"] == "RGX" and
              r["car"] == {"model_code": 4, "engine_code": 12, "propulsion_code": 1, "gearbox_code": 2, "ihu_level_code": 3, "amplifier_code": 2, "steering_code": 1, "driver_display_code": 2,
                           "head_up_display_code": 1, "connectivity_code": 1, "year": 2019} and sorted(r) == ["car", "format", "hardware", "homebrew", "unit"] and
              sum(len(v) for v in r.values() if isinstance(v, dict)) == 26, report)
        node = shutil.which("node")
        if node:                                            # the server's own check takes it, and changes nothing
            js = "import {clean} from %s; process.stdout.write(JSON.stringify(clean(JSON.parse(process.argv[1]))))" % json.dumps("file:///" + os.path.join(APP, "server", "src", "worker.js").replace("\\", "/"))
            got = subprocess.run([node, "--input-type=module", "-e", js, report], capture_output=True, text=True)
            check("telemetry: the server understands every field of it", got.returncode == 0 and json.loads(got.stdout) == r, got.stdout + got.stderr)

        ok = api("/api/telemetry?on=0", post=True)["ok"]
        refresh()
        end()
        t = begin(root)["telemetry"]
        refresh()
        check("telemetry: a no is kept, and nothing is sent", ok and t["asked"] and not t["on"] and posts == [], (t, posts))
        ok = api("/api/telemetry?on=1", post=True)["ok"]
        t = until(lambda t: t["state"] == "sent")
        check("telemetry: after a yes it is sent, word for word what is shown", ok and t["state"] == "sent" and len(posts) == 1 and posts[0][0] == "/v1/report" and
              posts[0][1] == t["report"] and posts[0][2] == "application/json", (t, posts))
        check("telemetry: nothing else goes along", sorted(l.split(":")[0].lower() for l in posts[0][3].strip().splitlines()) ==
              ["accept", "accept-encoding", "connection", "content-length", "content-type", "host", "user-agent"], posts[0][3])
        refresh()
        end()
        begin(root)
        refresh()
        check("telemetry: once for a version, also after a restart", len(posts) == 1, len(posts))
        open(os.path.join(data, "telemetry-sent"), "w").write("1")
        end()
        begin(root)
        refresh()
        check("telemetry: and again for another version", len(posts) == 2, len(posts))
        end()

        del posts[:]
        answer_with[0] = 500
        root, data = unit("down")
        begin(root)
        api("/api/telemetry?on=1", post=True)
        t = until(lambda t: t["state"] == "failed")
        for _ in range(4):
            refresh()
        s = api("/api/state")
        check("telemetry: a server that fails is tried three times, and nothing else notices", t["state"] == "failed" and len(posts) == 3 and s["repos"][0]["loaded"] and s["job"]["error"] == "", (t, len(posts)))
        end()
        answer_with[0] = 302
        begin(root)
        refresh()
        check("telemetry: it is not sent on to another address", len(posts) == 4 and not any("elsewhere" in p for p in Handler.asked) and posts[-1][0] == "/v1/report", posts[-1][0])
        end()
        answer_with[0] = 410
        begin(root)
        refresh(); refresh()
        t = told()
        end()
        begin(root)
        refresh()
        check("telemetry: the server can end it for this version", len(posts) == 5 and t["state"] == "closed", (len(posts), t))
        end()
        answer_with[0] = 200

        del posts[:]
        root, data = unit("hangs", "hang")
        begin(root)
        api("/api/telemetry?on=1", post=True)
        t = until(lambda t: t["state"] == "sent", 20)
        check("telemetry: settings of the car that never answer are left out", t["state"] == "sent" and set(json.loads(posts[0][1])["car"].values()) == {"unknown"}, t)
        check("telemetry: and are not asked again by this version", os.path.exists(os.path.join(data, "car-reading")))
        end()
        root, data = unit("crashes", "crash")
        begin(root)
        try:
            api("/api/telemetry/look", post=True)
        except OSError:
            pass
        code = running[-1].wait(10)
        running.pop()
        begin(root)
        api("/api/telemetry/look", post=True)
        t = until(lambda t: t["report"])
        check("telemetry: if they end the service, the next start leaves them alone", code == 3 and set(json.loads(t["report"])["car"].values()) == {"unknown"}, (code, t))
        end()

        del posts[:]
        root, data = unit("preview")
        t = begin(root, "--telemetry", "preview")["telemetry"]
        api("/api/telemetry/look", post=True)
        shown = until(lambda t: t["report"])["report"]
        api("/api/telemetry?on=1", post=True)
        refresh()
        check("telemetry: a preview shows it and sends nothing", t["preview"] and shown.startswith("{") and told()["on"] and posts == [], (t, posts))
    finally:
        while running:
            end()
