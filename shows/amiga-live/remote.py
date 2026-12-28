#!/usr/bin/env python3
"""Amiga Live: the phone pages of the guests and of the host, and what the Amiga asks for. Standard library only.

    python3 remote.py [--port 8091] [--address 192.0.2.10] [--list jukebox.list] [--qr]

    /                 guests: write to the Amiga, vote for what it plays next
    /host?pin=NNNN    the host: approve messages, skip, play now, clear, close
    /amiga/next  /amiga/pick  /amiga/state      plain text, for the programs on the Amiga

Everything is kept in memory: no message, name or address is written to disk (the only file written is the PIN, mode
600, and the QR picture if asked for).
"""
import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

HERE = Path(__file__).resolve().parent
WALL = "Amiga Wall"
MAX_TEXT, MAX_NAME, MAX_BODY = 80, 16, 2048
MAX_PENDING, MAX_QUEUED, MAX_KEPT, MAX_CLIENTS = 40, 60, 300, 40
NOT_TO_VOTE = {"Insert Coin", "Game Over", "Monitor Wall"}

# ---------------------------------------------------------------- text the Amiga can draw
HEART, STAR, SMILE, NOTE = "\x80", "\x81", "\x82", "\x83"
EMOJI = {}
for chars, mark in (("\u2764\u2665\u2661\U0001F495\U0001F496\U0001F497\U0001F493\U0001F499\U0001F49A\U0001F49B\U0001F49C"
                     "\U0001F9E1\U0001F5A4\U0001F90D\U0001F60D\U0001F970\U0001F618\U0001F49E\U0001F498\U0001F49D", HEART),
                    ("\u2B50\U0001F31F\u2728\u2605\u2606\U0001F389\U0001F38A\U0001F973\U0001F386\U0001F387", STAR),
                    ("\U0001F600\U0001F603\U0001F604\U0001F601\U0001F60A\U0001F642\U0001F606\U0001F602\U0001F923\U0001F609"
                     "\U0001F63A\u263A\U0001F605\U0001F60E\U0001F607\U0001F917\U0001F61C\U0001F61B\U0001F643", SMILE),
                    ("\U0001F3B5\U0001F3B6\U0001F3A4\U0001F3B8\u266A\u266B\U0001F3B9\U0001F3BA\U0001F57A\U0001F483", NOTE)):
    for c in chars:
        EMOJI[c] = mark
PLAIN = {"\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u00ab": '"',
         "\u00bb": '"', "\u2013": "-", "\u2014": "-", "\u2212": "-", "\u2026": "...", "\u20ac": "EUR", "\u00b4": "'",
         "\U0001F44D": "OK", "\u00ba": "o", "\u00aa": "a", "\u00b7": "-", "\u00d7": "x", "\u00f7": "/", "\u00d8": "O",
         "\u00f8": "o", "\u00c6": "AE", "\u00e6": "ae", "\u00df": "ss", "{": "(", "}": ")", "|": "/", "~": "-",
         "`": "'", "^": "'", "\u0152": "OE", "\u0153": "oe"}
# what the fonts of the Amiga can draw: ASCII and these letters and signs of ISO-8859-1
DRAWN = set(map(chr, range(32, 127))) | set("\u00a1\u00bf\u00c0\u00c1\u00c2\u00c4\u00c7\u00c8\u00c9\u00ca\u00cb\u00cc"
                                            "\u00cd\u00ce\u00cf\u00d1\u00d2\u00d3\u00d4\u00d6\u00d9\u00da\u00db\u00dc"
                                            "\u00e0\u00e1\u00e2\u00e4\u00e7\u00e8\u00e9\u00ea\u00eb\u00ec\u00ed\u00ee"
                                            "\u00ef\u00f1\u00f2\u00f3\u00f4\u00f6\u00f9\u00fa\u00fb\u00fc")


def clean(text):
    """Unicode from a phone to what goes to the Amiga (one character = one ISO-8859-1 byte, plus four pictures)."""
    if not isinstance(text, str):
        return ""
    out = []
    for c in unicodedata.normalize("NFC", text[:1000]):
        if c.isspace():
            out.append(" ")
        elif c in EMOJI:
            if not out or out[-1] != EMOJI[c]:
                out.append(EMOJI[c])
        elif c in PLAIN:
            out.append(PLAIN[c])
        elif unicodedata.category(c)[0] == "C":          # controls, formats, private use: ours are added by EMOJI only
            continue
        elif c in DRAWN:
            out.append(c)
        else:                                            # a letter with a sign we do not draw: the letter alone
            out.append("".join(b for b in unicodedata.normalize("NFKD", c) if b in DRAWN and b != " "))
    return re.sub(" +", " ", "".join(out)).strip()


def shown_text(text):
    """The same, for a phone."""
    return text.replace(HEART, "\u2665").replace(STAR, "\u2605").replace(SMILE, "\u263a").replace(NOTE, "\u266b")


# ---------------------------------------------------------------- forbidden words
def plain_words(text):
    t = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    # figures and signs used as letters, only inside a word: "p4labra", "c@sa"
    leet = {"4": "a", "@": "a", "3": "e", "1": "i", "0": "o", "5": "s", "$": "s", "7": "t"}
    t = re.sub(r"(?<=[a-z])[4@3105$7]+|[4@3105$7]+(?=[a-z])", lambda m: "".join(leet[c] for c in m.group()), t)
    words = re.findall(r"[a-z0-9]+", t)
    joined, run = [], []
    for w in words + [""]:                               # "p a l a b r a" counts as one word
        if len(w) == 1:
            run.append(w)
            continue
        if len(run) > 2:
            joined.append("".join(run))
        run = []
    return words + joined


class Words:
    def __init__(self, path):
        self.exact, self.starts, self.phrases = set(), [], []
        if path and Path(path).is_file():
            for line in Path(path).read_text(encoding="utf-8").splitlines():
                line = line.split("#")[0].strip()
                if not line:
                    continue
                star = line.endswith("*")
                parts = plain_words(line.rstrip("*"))
                if not parts:
                    continue
                if len(parts) > 1:
                    self.phrases.append(" " + " ".join(parts) + " ")
                elif star:
                    self.starts.append(parts[0])
                else:
                    self.exact.add(parts[0])

    def bad(self, text):
        words = plain_words(text)
        for w in words:
            for form in {w, re.sub(r"(.)\1{2,}", r"\1", w)}:            # "puuuuta"
                if form in self.exact or (form.endswith("s") and form[:-1] in self.exact) or \
                        (form.endswith("es") and form[:-2] in self.exact):
                    return True
                if any(form.startswith(s) for s in self.starts):
                    return True
        line = " " + " ".join(words) + " "
        return any(p in line for p in self.phrases)


# ---------------------------------------------------------------- the programs of the Amiga
def slug(name):
    return re.sub("[^a-z0-9]", "", name.lower())


def load_list(path):
    """name -> seconds, from the list the Amiga runs (name|seconds|screen|flags|directory|command)."""
    items = {}
    try:
        for line in Path(path).read_text(encoding="latin-1").splitlines():
            f = line.split("|")
            if len(f) == 6 and not line.startswith(("#", ";")) and f[1].isdigit():
                items[f[0]] = int(f[1])
    except OSError:
        print("no list at %s: nothing to vote for" % path)
    return items


# ---------------------------------------------------------------- what is going on (memory only)
class Live:
    def __init__(self, a):
        self.lock = threading.RLock()
        self.items = load_list(a.list)
        self.words = Words(a.bad)
        self.cooldown = a.cooldown
        self.boot = secrets.token_hex(3)
        self.salt = secrets.token_bytes(16)
        self.url = "http://%s:%d" % (a.address, a.port)
        self.messages = {}                  # id -> dict, in order of arrival
        self.next_id = self.next_seq = 1
        self.gen = self.skip = self.quit = self.guru = 0
        self.style, self.open, self.auto = "wall", True, a.auto
        self.votes, self.order, self.last_pick = {}, None, ""      # votes: who -> (item, when)
        self.last_write = {}                                        # who -> time
        self.fails, self.all_fails = {}, []                         # wrong PINs
        self.seen, self.playing, self.since, self.secs, self.on_screen = 0.0, "", 0.0, 0, 0

    def who(self, address):
        return hashlib.blake2b(address.encode(), key=self.salt, digest_size=8).hexdigest()

    # ---- messages
    def waiting(self):
        return [m for m in self.messages.values() if m["status"] in ("queued", "sent")]

    def queue(self, m, now_flag=False):
        m.update(status="queued", seq=self.next_seq, now=now_flag, offered="")
        self.next_seq += 1

    def trim(self):
        for k in list(self.messages):
            if len(self.messages) <= MAX_KEPT:
                break
            if self.messages[k]["status"] not in ("pending", "queued", "sent"):
                del self.messages[k]

    def write(self, who, token, body):
        now = time.time()
        with self.lock:
            if not self.open:
                return 403, {"error": "closed"}
            left = self.last_write.get(who, -1e9) + self.cooldown - now
            if left > 0:
                return 429, {"error": "wait", "seconds": int(left) + 1}
            text, name = clean(body.get("text")), clean(body.get("name"))[:MAX_NAME].strip()
            if not text:
                return 400, {"error": "empty"}
            if len(text) > MAX_TEXT:
                return 400, {"error": "long"}
            if self.words.bad(text) or self.words.bad(name) or self.words.bad(name + " " + text):
                return 400, {"error": "words"}
            statuses = [m["status"] for m in self.messages.values()]
            if statuses.count("pending") >= MAX_PENDING or statuses.count("queued") >= MAX_QUEUED:
                return 429, {"error": "full"}
            m = {"id": self.next_id, "name": name, "text": text, "status": "pending", "seq": 0, "now": False,
                 "offered": "", "owner": token, "at": now}
            self.next_id += 1
            self.messages[m["id"]] = m
            if self.auto:
                self.queue(m)
            self.last_write[who] = now
            if len(self.last_write) > 500:
                self.last_write = {k: t for k, t in self.last_write.items() if t > now - self.cooldown}
            self.trim()
            return 200, {"ok": True, "id": m["id"]}

    def vote(self, who, body):
        with self.lock:
            item = body.get("item")
            if not self.open:
                return 403, {"error": "closed"}
            if not isinstance(item, str) or item not in self.items or item in NOT_TO_VOTE:
                return 400, {"error": "item"}
            if who not in self.votes and len(self.votes) >= 500:
                return 429, {"error": "full"}
            self.votes[who] = (item, self.votes.get(who, (item, time.time()))[1])   # one each; it may be changed
            return 200, {"ok": True}

    def tally(self):
        count = {}
        for item, _ in self.votes.values():
            count[item] = count.get(item, 0) + 1
        return count

    def amiga_view(self):
        now = time.time()
        left = max(0, int(self.since + self.secs - now)) if self.playing else 0
        quiet = now - self.seen
        # a WHDLoad game has the whole machine: silence is expected until its time is over
        alive = bool(self.seen) and (quiet < 15 or (bool(self.playing) and now < self.since + self.secs + 90))
        return {"alive": alive, "playing": self.playing if alive else "", "left": left if alive else 0,
                "seen": int(quiet) if self.seen else None}

    def guest_view(self, who, token):
        with self.lock:
            now = time.time()
            count, order = self.tally(), sorted(self.waiting(), key=lambda m: (not m["now"], m["seq"]))
            mine = []
            for m in [m for m in self.messages.values() if m["owner"] == token][-3:]:
                status = {"rejected": "no", "skipped": "no"}.get(m["status"], m["status"])
                mine.append({"id": m["id"], "text": shown_text(m["text"]), "status": status,
                             "ahead": order.index(m) if m in order else 0})
            return {"open": self.open, "amiga": self.amiga_view(), "waiting": len(order), "mine": mine[::-1],
                    "items": [{"name": n, "secs": s, "votes": count.get(n, 0), "pic": slug(n)}
                              for n, s in self.items.items() if n not in NOT_TO_VOTE],
                    "vote": self.votes.get(who, ("",))[0], "order": self.order or "",
                    "cooldown": max(0, int(self.last_write.get(who, -1e9) + self.cooldown - now + 0.999))}

    # ---- the host
    def check_pin(self, who, given, pin):
        now = time.time()
        with self.lock:
            tries, until = self.fails.get(who, (0, 0))
            self.all_fails = [t for t in self.all_fails if t > now - 60]
            if now < until or len(self.all_fails) >= 20:
                return "locked"
            if hmac.compare_digest(str(given).encode("utf-8", "replace"), pin.encode()):
                self.fails.pop(who, None)
                return "ok"
            tries += 1
            self.all_fails.append(now)
            if len(self.fails) > 500:
                self.fails.clear()
            self.fails[who] = (0, now + 60) if tries >= 5 else (tries, 0)
            return "no"

    def host_view(self):
        with self.lock:
            count = self.tally()

            def row(m):
                return {"id": m["id"], "name": shown_text(m["name"]), "text": shown_text(m["text"]),
                        "status": m["status"], "on": bool(m["seq"]) and m["seq"] == self.on_screen}
            all_ = list(self.messages.values())
            queue = sorted(self.waiting(), key=lambda m: (not m["now"], m["seq"]))
            done = sorted((m for m in all_ if m["status"] == "shown"), key=lambda m: m["seq"])
            return {"pending": [row(m) for m in all_ if m["status"] == "pending"], "queue": [row(m) for m in queue],
                    "shown": [row(m) for m in done[-6:]][::-1], "open": self.open, "auto": self.auto,
                    "style": self.style, "amiga": self.amiga_view(), "order": self.order or "",
                    "items": [{"name": n, "votes": count.get(n, 0)} for n in self.items], "url": self.url}

    def host_do(self, body):
        action, value = body.get("action"), body.get("value")
        with self.lock:
            m = self.messages.get(body.get("id")) if isinstance(body.get("id"), int) else None
            if action == "approve" and m and m["status"] == "pending":
                self.queue(m)
            elif action == "reject" and m and m["status"] in ("pending", "queued", "sent"):
                if m["status"] == "sent":
                    self.skip = m["seq"]
                m["status"] = "rejected"
            elif action == "playnow" and m:
                self.queue(m, True)
                if self.playing != WALL and WALL in self.items:
                    self.order = WALL
            elif action == "skip":
                if self.on_screen:
                    self.skip = self.on_screen
                    for x in self.messages.values():
                        if x["seq"] == self.on_screen:
                            x["status"] = "skipped"
                    self.on_screen = 0
            elif action == "clear":
                self.gen += 1
                self.messages.clear()
                self.votes.clear()
                self.order = None
            elif action in ("open", "auto") and isinstance(value, bool):
                setattr(self, action, value)
            elif action == "style" and value in ("wall", "type", "mix"):
                self.style = value
            elif action == "guru":
                self.guru += 1
            elif action == "next" and isinstance(value, str) and value in self.items:
                self.order = value
                if self.playing == WALL and value != WALL:
                    self.quit += 1          # the Wall leaves at once; a game or demo cannot be interrupted
            elif action == "endwall":
                self.quit += 1
            else:
                return 400, {"error": "action"}
            return 200, {"ok": True}

    # ---- the Amiga
    def amiga_next(self, q):
        with self.lock:
            self.seen = time.time()
            me, got = q.get("me", "")[:16], q.get("got", "0")
            got = int(got) if got.isdigit() else 0
            show = int(q["show"]) if q.get("show", "").isdigit() else 0
            if q.get("boot") != self.boot:
                got = show = 0
            if q.get("wall") == "1" and self.playing != WALL:        # a Wall started by hand
                self.playing, self.since, self.secs = WALL, time.time(), 0
            self.on_screen = show
            for m in self.messages.values():
                if got and m["seq"] == got and m["status"] == "queued" and m["offered"] == me:
                    m["status"] = "sent"                            # it has arrived
                if show and m["seq"] == show and m["status"] in ("queued", "sent"):
                    m["status"] = "shown"
                    m["now"] = False
            lines = ["AMIGALIVE 1", "BOOT " + self.boot, "GEN %d" % self.gen, "SKIP %d" % self.skip,
                     "QUIT %d" % self.quit, "GURU %d" % self.guru, "STYLE " + self.style, "ADDR " + self.url]
            # not yet received; or received by a Wall that ended before showing it
            todo = sorted((m for m in self.messages.values()
                           if m["status"] == "queued" or (m["status"] == "sent" and m["offered"] != me)),
                          key=lambda m: (not m["now"], m["seq"]))
            if todo and (q.get("full") != "1" or todo[0]["now"]):
                m = todo[0]
                m["offered"], m["status"] = me, "queued"
                lines += ["MSG %d %d" % (m["seq"], m["now"]), "NAME " + m["name"], "TEXT " + m["text"]]
            lines += ["WAITING %d" % len(todo), "END"]
            return "\n".join(lines) + "\n"

    def amiga_pick(self):
        with self.lock:
            self.seen = time.time()
            item = None
            if self.order:
                item, self.order = self.order, None
            elif self.votes:
                count = self.tally()
                first = {}
                for name, when in self.votes.values():
                    first[name] = min(when, first.get(name, when))
                item = max(count, key=lambda n: (count[n], -first[n]))
                self.votes.clear()
            elif self.waiting() and self.last_pick != WALL and self.playing != WALL and WALL in self.items:
                item = WALL
            self.last_pick = item or ""
            return ("ITEM %s\n" % item if item else "NONE\n") + "END\n"

    def amiga_state(self, q):
        with self.lock:
            self.seen = time.time()
            name, secs = q.get("item", "")[:47], q.get("secs", "0")
            self.playing, self.since = name, time.time()
            self.secs = min(int(secs), 3600) if secs.isdigit() else 0
            self.on_screen = 0
            return "OK\nEND\n"


# ---------------------------------------------------------------- the web server
class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, *a):
        super().__init__(*a)
        self.room = threading.BoundedSemaphore(MAX_CLIENTS)

    def process_request(self, request, address):
        if not self.room.acquire(blocking=False):
            self.shutdown_request(request)
            return
        super().process_request(request, address)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.room.release()

    def handle_error(self, request, address):       # a phone that walks away is not news
        pass


class Handler(BaseHTTPRequestHandler):
    timeout = 6
    server_version, sys_version = "AmigaLive", ""
    live = pin = amigas = None

    def log_message(self, *a):                      # its lines would carry the addresses of the phones
        pass

    def reply(self, code, body, kind="application/json", extra=()):
        if isinstance(body, dict):
            body = json.dumps(body, ensure_ascii=False)
        if isinstance(body, str):
            body = body.encode("latin-1", "replace") if "iso-8859-1" in kind else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src "
                         "'unsafe-inline'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'")
        if not any(k == "Cache-Control" for k, _ in extra):
            self.send_header("Cache-Control", "no-store")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def token(self):
        m = re.search(r"(?:^|;\s*)al=([0-9a-f]{16})(?:;|$)", self.headers.get("Cookie", ""))
        return m.group(1) if m else ""

    def page(self, name, extra=()):
        self.reply(200, (HERE / "web" / name).read_bytes(), "text/html; charset=utf-8", extra)

    def do_GET(self):
        url = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query, max_num_fields=20).items()} if len(url.query) < 500 else {}
        live, path = self.live, url.path
        who = live.who(self.client_address[0])
        if path.startswith("/amiga/"):
            # the programs of the Amiga send no User-Agent; browsers always do
            if self.headers.get("User-Agent") or (self.amigas and self.client_address[0] not in self.amigas):
                return self.reply(403, {"error": "amiga only"})
            answer = {"/amiga/next": lambda: live.amiga_next(q), "/amiga/pick": live.amiga_pick,
                      "/amiga/state": lambda: live.amiga_state(q)}.get(path)
            if answer:
                return self.reply(200, answer(), "text/plain; charset=iso-8859-1")
        elif path == "/":
            cookie = () if self.token() else (("Set-Cookie", "al=%s; Path=/; Max-Age=86400; SameSite=Lax; HttpOnly"
                                               % secrets.token_hex(8)),)
            return self.page("guest.html", cookie)
        elif path == "/api/info":
            return self.reply(200, live.guest_view(who, self.token() or who))
        elif path == "/host":
            verdict = live.check_pin(who, q.get("pin", ""), self.pin) if "pin" in q else "ask"
            if verdict in ("ok", "ask"):
                return self.page("host.html")
            text = "Too many wrong PINs: wait a minute." if verdict == "locked" else "Wrong PIN."
            return self.reply(429 if verdict == "locked" else 403, text, "text/plain; charset=utf-8")
        elif path == "/api/host":
            verdict = live.check_pin(who, self.headers.get("X-Pin", ""), self.pin)
            if verdict == "ok":
                return self.reply(200, live.host_view())
            return self.reply(429 if verdict == "locked" else 403, {"error": verdict})
        elif re.fullmatch(r"/thumbs/[a-z0-9]{1,40}\.jpg", path):
            f = HERE / "web" / path[1:]
            if f.is_file():
                return self.reply(200, f.read_bytes(), "image/jpeg", (("Cache-Control", "max-age=3600"),))
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        path = urlsplit(self.path).path
        live = self.live
        who = live.who(self.client_address[0])
        length = self.headers.get("Content-Length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return self.reply(413, {"error": "size"})
        # only JSON: a form on another site cannot send that without asking first
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return self.reply(415, {"error": "type"})
        try:
            body = json.loads(self.rfile.read(int(length)).decode("utf-8"))
            assert isinstance(body, dict)
        except Exception:
            return self.reply(400, {"error": "json"})
        if path == "/api/message":
            return self.reply(*live.write(who, self.token() or who, body))
        if path == "/api/vote":
            return self.reply(*live.vote(who, body))
        if path == "/api/host":
            verdict = live.check_pin(who, body.get("pin", ""), self.pin)
            if verdict != "ok":
                return self.reply(429 if verdict == "locked" else 403, {"error": verdict})
            return self.reply(*live.host_do(body))
        self.reply(404, {"error": "not found"})


def read_pin(path):
    """Four figures, made once and kept in a file only its owner reads."""
    path = Path(path).expanduser()
    try:
        pin = path.read_text().strip()
        if not re.fullmatch(r"\d{4,8}", pin):
            raise ValueError
    except (OSError, ValueError):
        pin = "%04d" % secrets.randbelow(10000)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(pin + "\n")
    os.chmod(path, 0o600)
    return pin


def my_address():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))            # sends nothing: only picks the interface
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def qr_picture(url, folder):
    try:
        import qrcode
    except ImportError:
        print("no QR picture: the Python package 'qrcode' is not installed")
        return
    try:
        out = folder / "qr.png"
        qrcode.make(url, box_size=16, border=3).save(out)
    except Exception:                               # no Pillow: the same as a vector picture
        import qrcode.image.svg
        out = folder / "qr.svg"
        qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=16, border=3).save(str(out))
    print("QR picture:", out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8091)
    ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--address", default=None, help="the address guests type (default: this machine's)")
    ap.add_argument("--list", default=str(HERE / "jukebox.list"))
    ap.add_argument("--bad", default=str(HERE / "badwords.txt"))
    ap.add_argument("--pin-file", default="~/.amiga-live-pin")
    ap.add_argument("--cooldown", type=float, default=20, help="seconds between two messages of one phone")
    ap.add_argument("--auto", action="store_true", help="start with 'show without asking' on")
    ap.add_argument("--amiga", default="", help="only these addresses may use /amiga/ (commas); default: any")
    ap.add_argument("--qr", action="store_true", help="print the address and write a QR picture of it")
    a = ap.parse_args()
    a.address = a.address or my_address()
    Handler.live = Live(a)
    Handler.pin = read_pin(a.pin_file)
    Handler.amigas = set(filter(None, a.amiga.split(",")))
    server = Server((a.bind, a.port), Handler)
    print("guests  %s/" % Handler.live.url)
    print("host    %s/host?pin=%s" % (Handler.live.url, quote(Handler.pin)))
    print("PIN     %s   (kept in %s)" % (Handler.pin, a.pin_file))
    if a.qr:
        qr_picture(Handler.live.url + "/", HERE)
    print("", end="", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
