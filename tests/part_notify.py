"""The unit's notifications: what is told, only once, what the switches do, and that nothing is told with the recovery stick in.
On a PC the service writes down what it would hand to the screen's program; tests/arm_view.py has the rest of the way."""
import binascii
import zlib
from harness import *
from part_discover import answer, app_entry, publish as publish_repo

A, B, C, D = 0xA1, 0xA2, 0xA3, 0xA4
NAMES = {A: "Android Auto+", B: "Maps", C: "Radio", D: "Weather"}


def png(size, colour):
    part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", binascii.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) +
            part(b"IDAT", zlib.compress((b"\0" + colour * size) * size)) + part(b"IEND", b""))


def run(certs):
    web, repo, upd = (os.path.join(WORK, d) for d in ("web", "repo", "update-repo"))
    for full in ("ann/one", "bob/two"):
        publish_repo(web, full, {"format": 1, "name": full, "apps": [app_entry(0x100, "Thing")]})
    answer(web, ["ann/one"])
    serve_repo(web, WEB_PORT, certs)
    subprocess.check_call(REPO_TOOL + ["init", repo, "--name", "Notify test"], **QUIET)
    subprocess.check_call(REPO_TOOL + ["init", upd, "--name", "SPAppstore updates"], **QUIET)
    shutil.move(repo, os.path.join(web, "apps"))
    repo = os.path.join(web, "apps")
    serve_repo(upd, UPDATE_PORT, certs)
    icons = {A: png(84, b"\x10\x80\x40\xff"), B: png(300, b"\x80\x10\x40\xff")}        # the second is too large for the unit

    def publish(i, v):
        pkg = make_pkg(os.path.join(WORK, "app-%x-%d" % (i, v)), i, NAMES[i], v, {"icon.png": icons[i]} if i in icons else None)
        subprocess.check_call(REPO_TOOL + ["add", repo, pkg, "--version", "%d.0" % (v // 100)], **QUIET)
    for i in (A, B, C):
        publish(i, 100)
    root, app = make_unit("unit", certs)
    shutil.copytree(store_package(os.path.join(WORK, "store"), SVC, store_version(), b"x", certs), app, dirs_exist_ok=True)
    data, told, step = os.path.join(os.path.dirname(app), "data"), os.path.join(root, "notified.txt"), os.path.join(os.path.dirname(app), "data", "notify-step")
    asked = lambda: len([p for p in Handler.asked if "/api/search" in p])
    at = [0]

    def start():
        stop_services()
        time.sleep(0.4)
        subprocess.Popen([os.path.join(app, "SPAppstoreService.exe"), "--root", root, "--port", str(API_PORT), "--web", str(WEB_PORT), "--quick"], **QUIET)
        return state()["notify"]

    def lines():
        text = soon(lambda: open(told, encoding="utf-8").read()) or ""
        return [l.split("|") for l in text.splitlines()]

    def news(n=0, limit=15):
        """what was shown since the last time, when it is n or more: (title, text, picture)"""
        end = time.time() + (limit if n else 2.5)
        while time.time() < end:
            new = [tuple(l[1:]) for l in lines()[at[0]:] if l[1]]
            if n and len(new) >= n:
                break
            time.sleep(0.05)
        time.sleep(0.3)
        all_ = lines()
        new = [tuple(l[1:]) for l in all_[at[0]:] if l[1]]
        at[0] = len(all_)
        return new

    def look():
        job("/api/refresh")
        end = time.time() + 10
        while time.time() < end and api("/api/state")["discover"]["looking"]:
            time.sleep(0.05)
    queue = lambda *ids: job("/api/queue?apps=" + ",".join("0:0x%08X" % i for i in ids))
    switch = lambda what, on: api("/api/notify?what=%s&on=%d" % (what, on), post=True)
    try:
        s = start()
        check("notify: all of them are on as shipped", s == {"all": True, "updating": True, "ready": True, "apps": True, "repos": True, "why": ""}, s)
        while state()["repos"]:
            api("/api/repo/remove?index=0", post=True)
        add_repo("https://localhost:%d/apps/spappstore.json" % WEB_PORT)
        look()
        n = news()
        check("notify: what is there at the first look is no news", n == [], n)
        check("notify: repositories were searched for, once today", asked() == 1, asked())
        queue(A, B)
        n = news()
        check("notify: installing an app is no update", n == [] and len(state()["installed"]) == 2, n)

        publish(D, 100)
        look()
        n = news(1)
        own = os.path.basename(app) and "\\icon.png"
        check("notify: a new app is told about, with Homebrew's icon", len(n) == 1 and n[0][:2] == ("1 new app found", "Weather") and n[0][2].endswith(own), n)
        publish(A, 200)
        publish(B, 200)
        look()
        n = news(1)
        check("notify: updates are told about in one", len(n) == 1 and n[0][:2] == ("2 apps ready to update", "Android Auto+, Maps") and n[0][2].endswith(own), n)
        look()
        n = news()
        check("notify: each only once, and there is one search a day", n == [] and asked() == 1, (n, asked()))
        s = start()
        look()
        n = news()
        check("notify: nor again after a restart", n == [] and asked() == 1, (n, asked()))

        queue(A, B)
        n = news(3)
        pic = os.path.join(data, "notify", "0x%08X.png" % A)
        check("notify: each app has its own while it is updated: its icon, its name and the version", [x[:2] for x in n[:2]] == [("Android Auto+", "Downloading version 2.0"), ("Maps", "Downloading version 2.0")] and
              n[0][2].endswith("0x%08X.png" % A) and open(pic, "rb").read() == icons[A], n)
        check("notify: an icon that is too large for the unit is not used", len(n) > 1 and n[1][2].endswith(own), n)
        check("notify: and one says what was updated", len(n) == 3 and n[2][:2] == ("2 apps updated", "Android Auto+ 2.0, Maps 2.0") and n[2][2].endswith(own), n)
        end = time.time() + 10
        while time.time() < end:
            now = {l[0]: l[1] for l in lines()}             # the last of each tag: empty when it was taken away
            if not [x for x in now.values() if x in NAMES.values()]:
                break
            time.sleep(0.1)
        check("notify: those of the apps are taken away again", not [x for x in now.values() if x in NAMES.values()], now)
        check("notify: no safety mark is left", not os.path.exists(step))

        answer(web, ["ann/one", "bob/two"])
        api("/api/discover?again=1", post=True)
        n = news(1)
        check("notify: a new repository is told about", len(n) == 1 and n[0][:2] == ("1 new repository found", "bob/two") and n[0][2].endswith(own), n)

        # ---- the switches
        check("notify: there has to be such a switch", not switch("everything", 0)["ok"] and not api("/api/notify?what=all", post=True)["ok"])
        switch("updating", 0)
        publish(A, 300)
        look()
        n = news(1)
        check("notify: with one kind off the others go on", [x[0] for x in n] == ["1 app ready to update"], n)
        queue(A)
        n = news()
        check("notify: and that one is silent", n == [] and [a["version"] for a in state()["installed"] if int(a["id"], 16) == A] == ["3.0"], n)
        switch("all", 0)
        s = start()
        check("notify: the switches are kept", s["all"] is False and s["updating"] is False and s["ready"] is True, s)
        publish(A, 400)
        look()
        n = news()
        check("notify: with all off nothing is told", n == [], n)
        switch("updating", 1)
        switch("all", 1)
        n = news(1)
        check("notify: switching them on shows how one looks", [x[0] for x in n] == ["Notifications are on"], n)

        # ---- the recovery stick
        stick = os.path.join(root, "UH1")
        os.makedirs(stick)
        open(os.path.join(stick, "homebrew_recovery.txt"), "w").close()
        end = time.time() + 15
        while time.time() < end and state()["notify"]["all"]:
            time.sleep(0.1)
        s = state()["notify"]
        check("notify: the recovery stick switches them off, and it says so", s["all"] is False and "recovery stick" in s["why"], s)
        at[0] = len(lines())
        r = switch("all", 1)
        look()
        queue(A)
        n = news()
        check("notify: with it in they stay off, and nothing is told while an app is updated", not r["ok"] and "recovery stick" in r["error"] and n == [], (r, n))
        shutil.rmtree(stick)
        time.sleep(1.5)
        s = start()
        check("notify: they stay off without it, with the reason", s["all"] is False and "recovery stick" in s["why"], s)
        check("notify: until the user wants them again", switch("all", 1)["ok"] and state()["notify"]["why"] == "" and len(news(1)) == 1)
        stop_services()
        time.sleep(0.4)
        seen = os.path.join(data, "notify-seen")
        raw = open(seen, "rb").read()
        open(seen, "wb").write(b"\0\0\0\0" + raw[4:])       # the last search was on another day
        os.makedirs(stick)
        open(os.path.join(stick, "homebrew_recovery"), "w").close()
        publish(B, 300)
        before = asked()
        start()
        look()
        queue(B)
        n = news()
        check("notify: a stick that is in from the start: no notification, no search", n == [] and asked() == before and not state()["notify"]["all"], (n, asked() - before))
        shutil.rmtree(stick)
        time.sleep(1.5)
        switch("all", 1)
        news(1)
        look()
        check("notify: without it the search of the day is made", asked() == before + 1, asked() - before)

        # ---- a crash
        stop_services()
        time.sleep(0.4)
        open(step, "w").write("1")
        s = start()
        check("notify: a unit that went down with one has them off after that", s["all"] is False and "went down" in s["why"] and not os.path.exists(step), s)
        switch("all", 1)
        news(1)

        # ---- Homebrew itself
        newer = store_package(os.path.join(WORK, "store-next"), SVC_NEXT, store_version() + 1000, b"NEW", certs)
        subprocess.check_call(REPO_TOOL + ["add", upd, newer, "--version", "9"], **QUIET)
        look()
        n = news(1)
        check("notify: a newer Homebrew counts as an update", n and n[0][0] == "1 app ready to update" and n[0][1] == "Homebrew", n)
        api("/api/selfupdate", post=True)
        n = news(2, 40)
        check("notify: and says that it is downloaded, and then that it is there", [x[0] for x in n] == ["Homebrew", "1 app updated"] and n[0][1] == "Downloading version 9" and n[1][1].startswith("Homebrew "), n)
        check("notify: with no mark left that would switch them off", state()["notify"]["all"] and not os.path.exists(step), state()["notify"])
    finally:
        stop_services()
