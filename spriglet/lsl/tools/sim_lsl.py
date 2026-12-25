"""Runs the alpha scripts in a small simulated region with a fake server. Logic only: no viewer, physics or real timing.

Needs the Python package lummao, which compiles LSL with Tailslide and runs it. Put it in a throwaway environment:
    python -m venv ENV && ENV/Scripts/python -m pip install lummao
    ENV/Scripts/python spriglet/lsl/tools/sim_lsl.py
"""
import asyncio, base64, datetime, hashlib, hmac, json, os, random, re, sys, uuid
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import lummao
from lummao import Key, Quaternion, Vector

from check_lsl import load_kit

ALPHA = Path(__file__).resolve().parents[1] / "alpha"
CREATOR, PLAYER, OTHER = (Key(str(uuid.UUID(int=n))) for n in (1, 2, 3))
DAY = 86400
BLANK_KEY = "ab" * 32
NULL = Key("00000000-0000-0000-0000-000000000000")
FROG = ["sg.net", "sg.life", "sg.look", "sg.menu"]
GENES = ["BC", "BL", "PT", "ES", "EC", "PU", "FT", "TL", "GL", "VO"]
SELECT = {37}  # OBJECT_SELECT_COUNT
compiled: dict[str, type] = {}


def load(name: str):
    if name not in compiled:
        source = next(f for f in (ALPHA / f"{name}.lsl", Path(__file__).with_name(f"{name}.lsl")) if f.exists()).read_text("utf-8").replace("https://example.invalid", "https://server.test")
        source = source.replace('"example.invalid"', '"not.set"')
        source = re.sub(r'string (T_(\w+)) = TEXTURE_BLANK;', lambda m: f'string {m[1]} = "{m[2].lower()}";', source)  # as if uploaded
        # Tailslide's function list is older than llHMAC, so an old function with a marker stands in for it
        source = re.sub(r"^string g\w+;", lambda m: m[0] + "\nstring simHMAC(string k, string m, string a) { return llSHA256String(k + \"\\n@@\\n\" + m); }", source.replace("llHMAC(", "simHMAC("), count=1, flags=re.M)
        # The Windows build of lummao garbles these constants
        for constant, code in {"INVALID": 0xFDD0, "OBJECT": 0xFDD1, "ARRAY": 0xFDD2, "NULL": 0xFDD5, "TRUE": 0xFDD6, "FALSE": 0xFDD7}.items():
            source = re.sub(rf"\bJSON_{constant}\b", f'"{chr(code)}"', source)
        space = dict(vars(lummao))
        exec(lummao.convert_script(source), space)
        compiled[name] = space["Script"]
    return compiled[name]()


class Reset(Exception):
    pass


class Thing:
    """One object: links, linkset data and scripts."""

    def __init__(self, world, scripts, owner, creator=CREATOR, name="thing", desc="", links=(), data=None, pos=(10.0, 10.0, 20.0)):
        self.world, self.owner, self.creator, self.name, self.desc = world, owner, creator, name, desc
        self.key = Key(str(uuid.uuid4()))
        self.links = ["sg_body", *links]
        self.data, self.pos, self.text, self.alive = dict(data or {}), pos, "", True
        self.rot = Quaternion((0.0, 0.0, 0.0, 1.0))
        self.size, self.hops, self.selected = Vector((0.4, 0.4, 0.4)), 0, 0
        self.said, self.dialogs, self.params, self.particles, self.jumps = [], [], [], 0, []
        self.inventory = {"Blank frog": 0x8000}  # name -> what its owner may do. The next owner may do nothing
        self.worn, self.attached = [], 0
        self.faces, self.places, self.anims, self.texts = {}, {}, {}, {}  # by link name
        self.names, self.memory = scripts, {}
        self.scripts, self.timers, self.listens = {}, {}, {}
        world.things.append(self)
        for script in scripts:
            self.start(script)

    def start(self, name):
        script = load(name)
        self.scripts[name], self.timers[name], self.listens[name] = script, None, {}
        self.world.builtins(self, name, script)

    def reset(self):
        for name in self.names:
            self.start(name)

    def event(self, event, *args, only=None, detected=None):
        for name in [only] if only else self.names:
            self.scripts[name].queue_event(event, args, detected)

    def touch(self, who):
        self.event("touch_start", 1, detected=[lummao.DetectedDetails(Key=who)])

    def choose(self, button, who=None):
        channel = next(d[2] for d in reversed(self.dialogs) if button in d[1])
        self.world.chat(None, channel, button, None, who or self.owner)

    def rez(self, pos=None, owner=None):
        """Taken into the inventory and put down again: a new object key, the same linkset data."""
        self.key = Key(str(uuid.uuid4()))
        self.pos, self.owner = pos or self.pos, owner or self.owner
        self.event("on_rez", 0)
        if owner:
            self.event("changed", 128)

    def state(self):
        names = ["name", "sex", "stage", "next", "trust", "level", "hunger", "sick", "origin", "breeds", "cooldown", "matures", "wearing", "boost", "gifts", "wardrobe"]
        return dict(zip(names, self.data.get("sg.state", "").split("|")))


class World:
    def __init__(self, server):
        self.now, self.things, self.server, self.http, self.log = 1_800_000_000.0, [], server, [], []
        server.world = self
        self.lose = lambda sender, text: False  # True drops a message between objects
        self.given, self.worn, self.ages = [], {}, {}  # (avatar, item), avatar -> attached objects, avatar -> day of birth

    def chat(self, sender, channel, text, to=None, speaker=None, reach=None):
        if sender and self.lose(sender, text):
            return
        if to and channel == 0:
            sender.said.append(text)
        for thing in self.things:
            if not thing.alive or (to and thing.key != to) or (reach and sum((a - b) ** 2 for a, b in zip(sender.pos, thing.pos)) > reach ** 2):
                continue
            for name, listens in thing.listens.items():
                if sender is thing and name in sender.names:
                    continue
                for ch, by, exact in list(listens.values()):
                    who = sender.key if sender else speaker
                    if ch == channel and by in ("", NULL, who) and exact in ("", text):
                        thing.event("listen", channel, sender.name if sender else "Resident", who, text, only=name)

    def builtins(self, thing, name, script):
        f, world = script.builtin_funcs, self

        def details(key, wanted):
            other = next((t for t in world.things if t.key == key and t.alive), None)
            if not other:
                return []
            table = {1: other.name, 4: other.rot, 6: other.owner, 8: other.creator, 3: Vector(other.pos), next(iter(SELECT)): other.selected}
            return [table.get(w, 0) for w in wanted]

        def link_get(link, wanted):
            return [Vector((0.1, 0.0, 0.0)) if w == 33 else Quaternion((0.0, 0.0, 0.0, 1.0)) if w == 29 else Vector((0.2, 0.2, 0.2)) for w in wanted]

        def write(key, value):
            if thing.data.get(key) == value:
                return 5
            if value == "":
                thing.data.pop(key, None)
            else:
                thing.data[key] = value
            return 0

        def listen(channel, _name, by, text):
            handle = len(thing.listens[name]) + 1 + int(world.now)
            while handle in thing.listens[name]:
                handle += 1
            thing.listens[name][handle] = (channel, by, text)
            return handle

        def timer(seconds):
            thing.timers[name] = (world.now + seconds, seconds) if seconds else None

        def request(url, options, body):
            headers = {options[i + 1]: options[i + 2] for i in range(len(options)) if options[i] == 5 and isinstance(options[i], int)}
            key = Key(str(uuid.uuid4()))
            world.log.append((world.now, thing, url.removeprefix("https://server.test"), json.loads(body)))
            status, reply = world.server.answer(thing, url.removeprefix("https://server.test"), headers, body)
            if status:
                world.http.append((world.now + 1, thing, name, key, status, reply))
            return key

        def cord(_link, rules):
            thing.particles += bool(rules)
            thing.stopped = not rules

        def find(pattern, first, count):
            names = sorted(k for k in thing.data if re.search(pattern, k))
            return names[first:first + count] if count else names[first:]

        def region_pos(to):
            thing.pos = tuple(to)
            thing.jumps.append(thing.pos)
            return 1

        def agent_data(who, _what):
            key = Key(str(uuid.uuid4()))
            thing.event("dataserver", key, world.ages.get(who, "2010-01-31"), only=name)
            return key

        def digest(text):
            key, message = text.split("\n@@\n", 1)
            return base64.b64encode(hmac.new(key.encode(), message.encode(), hashlib.sha256).digest()).decode()

        def reset():
            raise Reset

        def die():
            thing.alive = False

        def move(link, params):
            thing.params.append(params)
            paint(link, params)
            if params and params[0] == 6:
                assert sum((a - b) ** 2 for a, b in zip(thing.pos, params[1])) < 100, "PRIM_POSITION reaches 10 m only"
                thing.pos, thing.rot, thing.size = tuple(params[1]), params[3], params[5]

        def paint(link, params):
            """Keeps what each face and link ends up with."""
            part, i, length = thing.links[max(link, 1) - 1] if link > 0 else "sg_body", 0, {6: 1, 7: 1, 8: 1, 17: 5, 18: 3, 20: 2, 26: 3,  29: 1, 30: 1, 33: 1, 34: 1, 38: 3}
            while i < len(params):
                rule, args = params[i], params[i + 1:i + 1 + length[params[i]]]
                i += 1 + len(args)
                if rule == 34:
                    part = thing.links[args[0] - 1]
                elif rule == 26:
                    thing.texts[part] = args[0]
                elif rule in (7, 29, 33):
                    thing.places.setdefault(part, {})[rule] = tuple(args[0])
                elif rule in (17, 18, 20, 38):
                    for side in range(8) if args[0] == -1 else [args[0]]:
                        thing.faces.setdefault(part, {}).setdefault(side, {})[rule] = args[1:]

        def keyframes(frames, _options):
            for step in frames[::3]:
                thing.pos = tuple(a + b for a, b in zip(thing.pos, step))
            thing.hops += bool(frames)

        def ray(start, end, _options):  # a floor at 20 m, and the frog himself
            return [thing.key, Vector(thing.pos), NULL, Vector((start[0], start[1], 20.0)), 2] if start[2] > 20.0 > end[2] else [thing.key, Vector(thing.pos), 1]

        async def nothing(*_):
            return 0

        f.update({n: nothing for n in ("llSetTexture", "llPlaySound", "llSensor", "llSleep")})
        table = {
            "llGetKey": lambda: thing.key, "llGetOwner": lambda: thing.owner, "llGetCreator": lambda: thing.creator,
            "llGetObjectDetails": details, "llGetRegionName": lambda: "Café Zoë ☕", "llGetUnixTime": lambda: int(world.now),
            "llGenerateKey": lambda: Key(str(uuid.uuid4())), "llSHA256String": digest,
            "llLinksetDataRead": lambda k: thing.data.get(k, ""), "llLinksetDataWrite": write,
            "llLinksetDataDelete": lambda k: 0 if thing.data.pop(k, None) is not None else 4,
            "llOwnerSay": lambda t: thing.said.append(t), "llSay": lambda c, t: world.chat(thing, c, t, reach=20.0),
            "llRegionSay": lambda c, t: world.chat(thing, c, t), "llRegionSayTo": lambda k, c, t: world.chat(thing, c, t, k),
            "llListen": listen, "llListenRemove": lambda h: thing.listens[name].pop(h, None), "llSetTimerEvent": timer,
            "llHTTPRequest": request, "llResetScript": reset, "llDie": die,
            "llMessageLinked": lambda _l, n, t, k: thing.event("link_message", 1, n, t, k),
            "llSetObjectName": lambda n: setattr(thing, "name", n), "llGetObjectName": lambda: thing.name, "llGetObjectDesc": lambda: thing.desc,
            "llSetText": lambda t, _c, _a: setattr(thing, "text", t), "llDialog": lambda w, t, b, c: thing.dialogs.append((t, b, c)),
            "llTextBox": lambda w, t, c: thing.dialogs.append((t, ["text"], c)),
            "llGetNumberOfPrims": lambda: len(thing.links), "llGetLinkName": lambda n: thing.links[n - 1], "llGetLinkNumber": lambda: 1,
            "llGetLinkNumberOfSides": lambda n: 8,
            "llSetLinkTextureAnim": lambda n, *a: thing.anims.__setitem__(thing.links[n - 1], a), "llGetLinkPrimitiveParams": link_get,
            "llSetLinkPrimitiveParamsFast": move, "llSetKeyframedMotion": keyframes, "llGetPos": lambda: Vector(thing.pos),
            "llGetScale": lambda: thing.size, "llGetRot": lambda: thing.rot, "llGetAttached": lambda: thing.attached,
            "llCastRay": ray, "llGetDisplayName": lambda k: "Alex", "llGetSunDirection": lambda: Vector((0.0, 0.0, 1.0)),
            "llGetInventoryName": lambda t, n: ([*thing.inventory, ""] + [""] * n)[n], "llGetInventoryNumber": lambda t: len(thing.inventory),
            "llGetInventoryType": lambda n: 6 if n in thing.inventory else -1, "llGetInventoryPermMask": lambda n, m: thing.inventory[n] if m == 1 else 0,
            "llGetInventoryKey": lambda n: Key(str(uuid.uuid5(uuid.NAMESPACE_URL, n))),
            "llGiveInventory": lambda k, n: world.given.append((k, n)),
            "llJsonSetValue": lambda j, path, v: json.dumps({**json.loads(j), path[0]: v}),
            "llGetAttachedList": lambda who: [t.key for t in world.worn.get(who, [])] or ["NOT FOUND"],
            "llSetRegionPos": region_pos, "llInstantMessage": lambda k, t: thing.said.append(t), "llRequestAgentData": agent_data,
            "llGetDate": lambda: str(datetime.datetime.fromtimestamp(world.now, datetime.timezone.utc).date()),
            "llLinksetDataFindKeys": find, "llLinksetDataReset": thing.data.clear,
            "llGetLinkKey": lambda n: thing.key, "llLinkParticleSystem": cord,
            "llParticleSystem": lambda p: setattr(thing, "particles", thing.particles + bool(p)),
        }
        for key, value in table.items():
            f[key] = value

    async def skip(self, seconds):
        """The same, but the days in the middle pass without events, as in a region that was down. Timers fire late, once."""
        await self.run(300)
        self.now += seconds - 900
        await self.run(600)

    async def run(self, seconds):
        """Virtual time. Events first, then the next timer or reply."""
        end = self.now + seconds
        while True:
            busy = True
            while busy:
                busy = False
                for thing in list(self.things):
                    for name in thing.names:
                        script = thing.scripts[name]
                        if thing.alive and script.event_queue:
                            busy = True
                            try:
                                await script.execute_one()
                            except Reset:
                                thing.start(name)
            due = [(t[0], i, n) for i, thing in enumerate(self.things) if thing.alive for n, t in thing.timers.items() if t]
            due += [(h[0], -1, h) for h in self.http]
            following = min(due, key=lambda d: d[0], default=None)
            if not following or following[0] > end:
                self.now = end
                return
            self.now = max(self.now, following[0])
            if following[1] < 0:
                reply = following[2]
                self.http.remove(reply)
                _, thing, name, key, status, body = reply
                thing.event("http_response", key, status, [], body, only=name)
            else:
                thing = self.things[following[1]]
                every = thing.timers[following[2]][1]
                thing.timers[following[2]] = (self.now + every, every)
                thing.event("timer", only=following[2])


BUGS = ("fruit_fly", "cricket", "worm", "moth")
CLOTHES = ("strawberry_hat", "garden_hat", "ducky_hat", "wizard_hat", "sheriff_hat", "propeller_cap")
FROG_FIELDS = {"/v1/check-in": set(), "/v1/breed": {"partner_id", "request_id", "ruleset_version"}, "/v1/resend": {"child_id"},
               "/v1/gift": {"request_id", "kind", "item_code"}, "/v1/wear": {"request_id", "item_code"}, "/v1/release": {"request_id"}}
SPOT_FIELDS = {"/v1/spot/quota": {"avatar_id"}, "/v1/spot/catch": {"avatar_id", "request_id", "frogs"}, "/v1/claw/play": {"avatar_id", "request_id", "hit"},
               "/v1/shop/quota": {"avatar_id"}, "/v1/shop/buy": {"avatar_id", "request_id", "item_code"}, "/v1/post/resend": {"avatar_id"}}


PRICES = {"home": 300, "jar_cricket": 20, "jar_worm": 20, "soup": 10, "strawberry_hat": 20, "garden_hat": 20, "propeller_cap": 50, "ducky_hat": 50, "wizard_hat": 50, "sheriff_hat": 50}


class No(Exception):
    def __init__(self, status, code, **more):
        self.status, self.body = status, {"ok": False, "code": code, **more}


class Server:
    """Strict about signatures and fields. The rules are those of PROTOCOL.md, without epochs, copies and real genetics."""

    def __init__(self):
        self.frogs, self.tokens, self.children, self.script, self.skew = {}, {}, {}, [], 0
        self.done, self.spots, self.caught, self.coins, self.games = {}, {}, {}, {}, {}
        self.bought, self.housed = {}, set()
        self.bites, self.prize, self.luck = [], "soup", random.Random(3)  # bites: what the next pulls give
        self.scale = 1  # days until he grows up are divided by this

    def frog(self, sex="m", stage="adult", trust=10, owner=PLAYER, pending=False, **more):
        n = len(self.frogs) + 1
        frog = {"id": str(uuid.UUID(int=1000 + n)), "secret": f"{n:064x}", "name": f"Spriglet #{n}", "sex": sex, "stage": stage, "trust": trust,
                "epoch": 1, "undelivered": [], "seen": 0, "next": 0, "owner": owner, "pending": pending, "claimed": None, "hunger": 80.0, "sick": False,
                "wearing": "", "boosts": {}, "gift_day": (0, 0), "breeds": 3, "rest": 0, "born": None, "queued": False, "gone": "", **more}
        self.frogs[frog["id"]] = frog
        return frog

    def token(self, frog):
        token = f"token-{len(self.tokens) + 1}"
        self.tokens[token] = frog
        return token

    @property
    def now(self):
        return int(self.world.now) + self.skew

    def level(self, frog):
        return sum(frog["trust"] >= n for n in (3, 10, 25, 50))

    def left(self, f):
        day, used = f["gift_day"]
        limit = 4 if f["wearing"] == "wizard_hat" and f["boosts"]["wizard_hat"] > self.now else 3
        return max(0, limit - used * (day == self.now // DAY))

    def grow(self, f):
        if f["born"] is None:
            return
        days = (self.now - f["born"]) / DAY * self.scale
        f["stage"] = "jelly" if days < 2 else "baby" if days < 5 else "kid" if days < 7 else "adult"
        f["next"] = next((f["born"] + int(d * DAY / self.scale) for d in (2, 5, 7) if days < d), 0)

    def state(self, f):
        self.grow(f)
        look = {g: g + "01" for g in GENES}
        return {"animal_id": f["id"], "name": f["name"], "epoch": f["epoch"], "origin": "founder", "generation": 0, "parents": f.get("parents", []), "sex": f["sex"],
                "look": look, "genotype": {g: [g + "01"] * 2 for g in GENES}, "stage": f["stage"], "born_at": self.now, "next_stage_at": f["next"],
                "matures_at": self.now, "trust": f["trust"], "trust_level": self.level(f), "hunger": int(f["hunger"]), "sick": f["sick"],
                "wearing": f["wearing"], "boost_until": f["boosts"].get(f["wearing"], 0), "wardrobe": list(f["boosts"]), "gifts_left": self.left(f),
                "breeds_left": f["breeds"], "cooldown_until": f["rest"], "undelivered": f["undelivered"], "server_time": self.now, "next_check_in_s": 1800,
                "ruleset_version": "2.0.0-alpha.1", "manifest_version": "2.0.0-alpha.1"}

    def answer(self, thing, path, headers, raw):
        """(status, body). Entries in self.script override the next answers: (path, status, body).
        "lost" as status: the server does it, but the reply never arrives."""
        body = json.loads(raw)
        assert len(raw.encode()) <= 4096
        if path.endswith("/bind"):
            assert set(body) == {"bind_token", "region"} and not headers, body
        else:
            if path == "/v1/claim":
                secret, fields = BLANK_KEY, {"region", "sent_at"}
            elif path in FROG_FIELDS:
                secret, fields = self.frogs[body["animal_id"]]["secret"], {"animal_id", "epoch", "region", "sent_at"} | FROG_FIELDS[path]
                assert type(body["epoch"]) is int, body
            else:
                secret, fields = self.spots[body["spot_id"]], {"spot_id", "region", "sent_at"} | SPOT_FIELDS.get(path, set())
            message = f"SPRIGLET1\n{path}\n{thing.key}\n{thing.owner}\n{raw}"
            good = base64.b64encode(hmac.new(secret.encode(), message.encode(), hashlib.sha256).digest()).decode()
            assert headers.get("X-Spriglet-Signature") == good, "bad signature"
            assert set(body) - ({"sent"} if path == "/v1/post/next" else set()) == fields, body
            assert type(body["sent_at"]) is int, body
            if abs(body["sent_at"] - self.now) > 300:
                return 401, json.dumps({"ok": False, "code": "CLOCK_SKEW", "server_time": self.now})
        planned = next((s for s in self.script if s[0] == path), None)
        if planned:
            self.script.remove(planned)
            if planned[1] != "lost":
                return planned[1], planned[2] if isinstance(planned[2], str) else json.dumps({"ok": False, **planned[2]})
        try:
            if path in FROG_FIELDS:
                f = self.frogs[body["animal_id"]]
                if f["gone"] and f["gone"] != body.get("request_id"):
                    raise No(410, "INSTANCE_REVOKED")
            status, reply = 200, {"ok": True, **getattr(self, re.sub(r"\W", "_", path[4:]))(body, thing)}
        except No as no:
            status, reply = no.status, no.body
        text = json.dumps(reply, ensure_ascii=False)
        assert len(text.encode()) < 2048, "reply too long"
        return (499, "") if planned else (status, text)

    def give_identity(self, frog, thing):
        frog["claimed"], frog["claimed_at"] = thing.key, self.now
        return {**self.state(frog), "animal_key": frog["secret"]}

    def bind(self, body, thing):
        return self.give_identity(self.tokens[body["bind_token"]], thing)

    def claim(self, body, thing):
        mine = [f for f in self.frogs.values() if f["pending"] and f["owner"] == thing.owner]
        for f in mine:
            if f["claimed"] == thing.key:
                return self.give_identity(f, thing)
        held = [f for f in mine if f["claimed"] and self.now - f["claimed_at"] < 600]
        free = [f for f in mine if f not in held]
        if not free:
            raise No(404, "NOTHING_PENDING", retry_in_s=min((600 - self.now + f["claimed_at"] for f in held), default=0))
        return self.give_identity(free[0], thing)

    def check_in(self, body, thing):
        frog = self.frogs[body["animal_id"]]
        frog["pending"] = frog["queued"] = False
        for parent in self.frogs.values():
            if frog["id"] in parent["undelivered"]:
                parent["undelivered"].remove(frog["id"])
        if frog["seen"] and frog["stage"] != "jelly":
            frog["hunger"] = max(0.0, frog["hunger"] - min(2.0, (self.now - frog["seen"]) / 3600) * 100 / 72)
        frog["seen"] = self.now
        return self.state(frog)

    def breed(self, body, thing):
        if body["request_id"] not in self.children:
            parents = [self.frogs[body[k]] for k in ("animal_id", "partner_id")]
            shy = [p["id"] for p in parents if self.level(p) < 2]
            if shy:
                raise No(422, "NOT_TAME", animal_ids=shy)
            if self.now - parents[1]["seen"] > 120:
                raise No(422, "PARTNER_NOT_PRESENT")
            child = self.frog("f", "jelly", trust=0, owner=thing.owner, pending=True, born=self.now, queued=True, parents=[p["name"] for p in parents])
            self.children[body["request_id"]] = child
            for p in parents:
                p["undelivered"].append(child["id"])
                p["breeds"] -= 1
                p["rest"] = self.now + 7 * DAY
        child = self.children[body["request_id"]]
        return {"child_id": child["id"], "child_name": child["name"], "child_sex": child["sex"], "child_look": {}, "cooldown_until": self.now + 7 * DAY}

    def resend(self, body, thing):
        child = self.frogs[body["child_id"]]
        if not child["pending"]:
            raise No(409, "ALREADY_DELIVERED")
        child["queued"] = True
        child["listed"] = 0
        return {"child_id": child["id"], "queued": True}

    def count(self, f):
        if not self.left(f):
            return False
        f["gift_day"] = (self.now // DAY, f["gift_day"][1] * (f["gift_day"][0] == self.now // DAY) + 1)
        f["trust"] += 1
        return True

    def gift(self, body, thing):
        f, kind, code = self.frogs[body["animal_id"]], body["kind"], body["item_code"]
        assert code in {"food": (*BUGS, "soup"), "treat": BUGS, "meal": BUGS, "wear": CLOTHES}[kind], body
        assert f["stage"] != "jelly", "a gift for a bubble"
        if body["request_id"] not in self.done:
            reason = ""
            if kind == "wear" and code in f["boosts"] and (f["boosts"][code] > self.now or code in CLOTHES[:2]):
                reason = "HAVE_IT"
            else:
                if kind == "wear":
                    f["wearing"] = code
                    f["boosts"][code] = 0 if code in CLOTHES[:2] else self.now + 7 * DAY
                if kind in ("food", "meal"):
                    f["hunger"] = 100.0
                    f["sick"] = f["sick"] and code != "soup"
                if kind != "meal" and not self.count(f):
                    reason = "DAILY_LIMIT"
            self.done[body["request_id"]] = (kind != "meal" and not reason, reason)
            f.setdefault("log", []).append((kind, code, reason))
        counted, reason = self.done[body["request_id"]]
        s = self.state(f)
        return {"counted": counted, "reason": reason, **{k: s[k] for k in ("trust", "trust_level", "hunger", "sick", "gifts_left", "wearing", "boost_until")}}

    def wear(self, body, thing):
        f, code = self.frogs[body["animal_id"]], body["item_code"]
        if code and code not in f["boosts"]:
            raise No(422, "NOT_IN_WARDROBE")
        if body["request_id"] not in self.done:
            self.done[body["request_id"]] = bool(code) and code != f["wearing"] and self.count(f)
            f["wearing"] = code
        s = self.state(f)
        return {"counted": self.done[body["request_id"]], **{k: s[k] for k in ("wearing", "boost_until", "trust", "trust_level", "gifts_left")}}

    def release(self, body, thing):
        self.frogs[body["animal_id"]]["gone"] = body["request_id"]
        return {"released": True}

    # Spot and post
    def spot_bind(self, body, thing):
        spot = str(uuid.UUID(int=5000 + len(self.spots)))
        self.spots[spot] = f"{len(self.spots) + 1:x}" * 64
        return {"spot_id": spot, "spot_key": self.spots[spot]}

    def left_for(self, who):
        """Frogs this week, bugs and coins today."""
        def used(kind, span):
            return sum(c["who"] == who and c["got"] == kind and (c["at"] - 4 * DAY) // span == (self.now - 4 * DAY) // span for c in self.caught.values())
        return {"frogs_left": 2 - used("frog", 7 * DAY), "bugs_left": 3 - used("bug", DAY), "coins_left": 3 - used("coin", DAY)}

    def waiting(self, who):
        return sum(f["pending"] and f["owner"] == Key(who) for f in self.frogs.values())

    def spot_quota(self, body, thing):
        who = body["avatar_id"]
        return {**self.left_for(who), "coins": self.coins.get(who, 0), "resets_at": (self.now // DAY + 1) * DAY, "pending": self.waiting(who)}

    def spot_catch(self, body, thing):
        who = body["avatar_id"]
        assert type(body["frogs"]) is bool, body
        if body["request_id"] not in self.caught:
            left, had = self.left_for(who), sum(c["who"] == who and c["got"] == "frog" for c in self.caught.values())
            frogs = left["frogs_left"] if body["frogs"] and self.waiting(who) < 2 else 0
            pool = ["frog"] * frogs + ["bug"] * left["bugs_left"] + ["coin"] * left["coins_left"]
            if not pool:
                raise No(422, "CATCH_LIMIT", resets_at=(self.now // DAY + 1) * DAY, frogs_left=left["frogs_left"], pending=self.waiting(who))
            got = "frog" if frogs and had < 2 else self.bites.pop(0) if self.bites else self.luck.choice(pool)
            entry = {"who": who, "got": got, "at": self.now}
            if got == "frog":
                entry["frog"] = self.frog("mf"[had % 2], trust=0, owner=Key(who), pending=True, **({} if had < 2 else {"born": self.now, "breeds": 1}))
            elif got == "coin":
                self.coins[who] = self.coins.get(who, 0) + 5
            self.caught[body["request_id"]] = entry
        c, more = self.caught[body["request_id"]], {}
        if c["got"] == "bug":
            more = {"kind": "treat", "item_code": "moth"}
        elif c["got"] == "coin":
            more = {"coins": self.coins[who]}
        else:
            f = c["frog"]
            self.grow(f)
            more = {"animal_id": f["id"], "name": f["name"], "sex": f["sex"], "stage": f["stage"], "look": {}}
        return {"got": c["got"], **self.left_for(who), **more}

    def claw_play(self, body, thing):
        who = body["avatar_id"]
        assert type(body["hit"]) is bool, body
        if body["request_id"] not in self.games:
            if self.coins.get(who, 0) < 5:
                raise No(422, "NO_COINS", coins=self.coins.get(who, 0), price=5)
            self.coins[who] -= 5 if self.prize != "coins" else 0
            self.games[body["request_id"]] = (body["hit"], self.prize if body["hit"] else "worm")
        code = self.games[body["request_id"]][1]
        if code == "coins":
            return {"kind": "coins", "item_code": "", "coins": self.coins[who]}
        return {"kind": "wear" if code in CLOTHES else "food" if code == "soup" else "treat", "item_code": code, "coins": self.coins[who]}

    def price(self, who, code):
        return 0 if code == "home" and who not in self.housed else PRICES[code]

    def shop_quota(self, body, thing):
        who = body["avatar_id"]
        return {"coins": self.coins.get(who, 0), "free_home": who not in self.housed, "prices": {c: self.price(who, c) for c in PRICES}}

    def shop_buy(self, body, thing):
        who, code = body["avatar_id"], body["item_code"]
        if body["request_id"] not in self.bought:
            price, coins = self.price(who, code), self.coins.get(who, 0)
            if coins < price:
                raise No(422, "NO_COINS", coins=coins, price=price)
            self.coins[who] = coins - price
            self.bought[body["request_id"]] = code
            if code == "home":
                self.housed.add(who)
        assert self.bought[body["request_id"]] == code, "REQUEST_ID_REUSED"
        kind = "home" if code == "home" else "jar" if code.startswith("jar") else "food" if code == "soup" else "wear"
        return {"kind": kind, "item_code": code, "coins": self.coins[who]}

    def post_next(self, body, thing):
        for n in body.get("sent", []):
            self.frogs[n]["queued"] = False
        out = []
        for f in self.frogs.values():
            if f["pending"] and f["queued"] and self.now - f.get("listed", 0) >= 300 and len(out) < 5:
                f["listed"] = self.now
                out.append({"avatar_id": str(f["owner"]), "animal_id": f["id"]})
        return {"waiting": out}

    def post_resend(self, body, thing):
        mine = [f for f in self.frogs.values() if f["pending"] and f["owner"] == Key(body["avatar_id"])][:5]
        for f in mine:
            f["queued"], f["listed"] = True, 0
        return {"queued": len(mine)}


PARTS = ("sg_eyes", "sg_arm_l", "sg_arm_r", "sg_wear", "sg_tail", "sg_young", "sg_leaf")
CH = -7340217


def make():
    server = Server()
    return World(server), server


def living(world, frog, owner=PLAYER, **more):
    data = {"sg.id": frog["id"], "sg.key": frog["secret"], "sg.epoch": str(frog["epoch"]), "sg.owner": str(owner), **more.pop("data", {})}
    return Thing(world, FROG, owner, name=frog["name"], links=PARTS, data=data, **more)


def blank_frog(world, owner=PLAYER, **more):
    return Thing(world, FROG, owner, name="Blank frog", links=PARTS, data={"sg.blank": BLANK_KEY, "sg.owner": str(owner)}, **more)


def house(world, owner=PLAYER, pos=(10.0, 14.0, 20.60095), **more):
    """With an empty bowl. data={} makes a new one, with the first 20 meals."""
    more.setdefault("data", {"home.filled": str(owner)})
    home = Thing(world, ["sg.home"], owner, links=("sg_door", "sg_bowl"), name="Home", pos=pos, **more)
    home.inventory = {"Spriglet worm stick": 0x8000}
    return home


def named(code):
    """What the object for an item code is called, in the shop and in the player's inventory."""
    return "Spriglet " + code.replace("_", " ")


def item(world, desc, owner=PLAYER, **more):
    return Thing(world, ["sg.item"], owner, desc=desc, **more)


def meals(home):
    return sum(int(n) for n in home.data.get("home.food", "").split("|")[1::2])


def words(frog):
    """What floats above him, whichever link carries it."""
    return "\n".join(t for t in (frog.texts.get("sg_eyes", frog.texts.get("sg_body", "")), frog.texts.get("sg_leaf", "")) if t)


def floor(frog):
    return round(frog.pos[0], 2), round(frog.pos[1], 2)


def places(home):
    return {k[7:]: v.split("|") for k, v in home.data.items() if k.startswith("home.p.")}


def calls(world, path, thing=None):
    return [entry for entry in world.log if entry[2] == path and thing in (None, entry[1])]


async def press(world, thing, *buttons, who=PLAYER):
    """Touches it and goes through its menus."""
    thing.touch(who)
    await world.run(3)
    for button in buttons:
        assert button in thing.dialogs[-1][1], (button, thing.dialogs[-1])
        thing.choose(button, who)
        await world.run(3)


# ---- Tests

async def test_two_empty_homes_keep_one_place():
    # Side by side, both offer a place to a frog who wakes up. The one he does not take is free again at once
    world, server = make()
    homes = house(world), house(world, pos=(10.0, 6.0, 20.60095))
    await world.run(5)
    frogs = []
    for n in range(4):
        frogs.append(living(world, server.frog(trust=12), pos=(10.0 + n / 2, 10.0, 20.17)))
        await world.run(150)
        assert sum(len(places(h)) for h in homes) == n + 1, [places(h) for h in homes]
    assert all(f.data["sg.home"] for f in frogs)
    # Who really lived there keeps his place for the 7 days, also when he moves
    lives = next(h for h in homes if h.data["home.id"] == frogs[0].data["sg.home"])
    await world.run(400)
    world.chat(frogs[0], CH, "SG1|FROG|" + frogs[0].data["sg.id"] + "|elsewhere|" + frogs[0].data["sg.state"], None, PLAYER)
    await world.run(2)
    assert frogs[0].data["sg.id"] in places(lives)


async def test_he_says_what_to_do():
    world, server = make()
    frog = living(world, server.frog(trust=0))
    await world.run(30)
    assert not any("Three gifts" in t for t in frog.said), "no home yet"
    house(world)
    await world.run(90)
    frog.reset()
    await world.run(60)
    assert sum("Three gifts a day" in t for t in frog.said) == 1, frog.said
    # The tenth gift: he says it himself, and his owner reads what friends can do
    friend = living(world, server.frog(trust=9), pos=(11.0, 10.0, 20.17))
    await world.run(60)
    item(world, "treat|worm", pos=(11.0, 10.2, 20.0))
    await world.run(5)
    assert "You are my friend now" in words(friend).replace("\n", " "), words(friend)
    assert sum("is your friend now" in t and "choose Breed" in t for t in friend.said) == 1, friend.said
    old = living(world, server.frog(trust=30, parents=["Spriglet #1", "Spriglet #2"], stage="kid"), pos=(9.0, 10.0, 20.17))
    await world.run(60)
    assert not any("Three gifts" in t for t in old.said), old.said
    await press(world, old, "Status")
    assert "Parents: Spriglet #1 and Spriglet #2" in old.dialogs[-1][0], old.dialogs[-1]


async def test_signatures():
    world, _ = make()
    frog = Thing(world, FROG, PLAYER, links=PARTS)
    await world.run(3)
    world.chat(None, 7340, "selftest", None, PLAYER)
    await world.run(1)
    assert "Signature self-test: PASS" in frog.said, frog.said


async def open_spot(world, server, kind="sg.catch", owner=CREATOR, pos=(60.0, 60.0, 20.0)):
    spot = Thing(world, [kind], owner, links=("sg_claw", "sg_prize") if kind == "sg.claw" else ("sg_spot_eyes", "sg_spot_worm", "sg_spot_coin"), name=kind, pos=pos)
    spot.inventory.update({named(g): 0x8000 for g in ((*BUGS, "soup", *CLOTHES) if kind == "sg.claw" else (*PRICES, "worm_stick") if kind == "sg.shop" else BUGS)})
    await world.run(1)
    if kind != "sg.post":
        spot.touch(owner)
    else:
        await press(world, spot, "Connect", who=owner)
    await world.run(1)
    world.chat(None, spot.dialogs[-1][2], "spot-token", None, owner)
    await world.run(5)
    assert "Connected." in spot.said, spot.said
    return spot


def wear_stick(world, who=PLAYER, name="Spriglet worm stick", creator=CREATOR):
    world.worn[who] = [Thing(world, ["sg.stick"], who, creator=creator, name=name, links=("sg_tip",))]


async def until(world, thing, state, seconds=30):
    for _ in range(seconds * 20):
        if thing.scripts[thing.names[0]].gGame == state:
            return True
        await world.run(0.05)
    return False


HIDDEN, UP, LATE = 2, 3, 4


async def catch(world, spot, who=PLAYER):
    spot.touch(who)
    assert await until(world, spot, UP), spot.said[-3:]
    spot.touch(who)
    await world.run(8)


async def test_first_catch_to_grown_baby():
    """The player's first week in one run."""
    world, server = make()
    spot, post = await open_spot(world, server), await open_spot(world, server, "sg.post", pos=(200.0, 200.0, 20.0))
    home = house(world, data={})
    await world.run(5)
    await press(world, home, "Worm stick")
    assert world.given == [(PLAYER, "Spriglet worm stick")], world.given
    wear_stick(world)
    frogs = []
    for n in range(2):
        await catch(world, spot)
        assert world.given[-1] == (PLAYER, "Blank frog") and len(world.given) == n + 2, (world.given, spot.said)
        frogs.append(blank_frog(world, pos=(10.0 + n, 10.0, 20.0)))
        await world.run(60)
    he, she = frogs
    server.scale = 7  # the baby grows up in a day
    assert [f.state()["sex"] for f in frogs] == ["m", "f"] and all(f.state()["stage"] == "adult" for f in frogs)
    assert len(places(home)) == 2 and all(f.data["sg.in"] == "in" for f in frogs)
    assert floor(he) == (10.04, 14.24) and floor(she) == (10.04, 13.75), (he.pos, she.pos)
    item(world, "jar|worm|20", pos=(10.0, 13.0, 20.0))
    await world.run(30)
    assert meals(home) == 40, home.data
    days = 0
    while any(f.state()["level"] < "2" for f in frogs):
        days += 1
        assert days < 6
        for f in frogs:
            for _ in range(3):
                await press(world, f, "Feed")
                await world.run(20)
        await world.skip(DAY - 200)
    assert days == 4, days
    await world.run(120)
    assert all(f.data["sg.in"] == "out" for f in frogs) and all(f.pos[0] > 10.5 for f in frogs), "did not come out"
    await press(world, he, "Breed", )
    await world.run(6)
    await press(world, he, "Breed")
    await world.run(6)
    he.choose("1")
    await world.run(1)
    he.choose("Yes")
    await world.run(60)
    child = next(iter(server.children.values()))
    assert world.given[-1] == (PLAYER, "Blank frog") and len(world.given) == 4, world.given
    baby = blank_frog(world, pos=(11.0, 11.0, 20.0))
    await world.run(60)
    assert baby.data["sg.id"] == child["id"] and baby.state()["stage"] == "jelly" and not calls(world, "/v1/gift", baby)
    await world.run(2 * DAY / 7 + 60)
    assert baby.state()["stage"] == "baby" and baby.particles == 1
    await world.run(5 * DAY / 7 + 60)
    assert baby.state()["stage"] == "adult" and "need a home" in words(baby) and len(places(home)) == 2, words(baby)
    second = house(world, pos=(10.0, 6.0, 20.60095))
    await world.run(90)
    assert set(places(second)) == {child["id"]} and "need a home" not in words(baby), words(baby)
    assert all(f.data["sg.home"] == home.data["home.id"] for f in frogs) and baby.data["sg.in"] == "in"


async def test_bind_with_an_operator_token():
    world, server = make()
    founder = server.frog()
    post = await open_spot(world, server, "sg.post")
    await press(world, post, "Enter token", who=CREATOR)
    world.chat(None, post.dialogs[-1][2], f"{server.token(founder)} {PLAYER}", None, CREATOR)
    await world.run(1)
    wrong = Thing(world, FROG, OTHER, links=PARTS)
    await world.run(40)
    assert "sg.id" not in wrong.data, "a stranger's shell got the token"
    founder["epoch"] = 2
    shell = Thing(world, FROG, PLAYER, links=PARTS)
    await world.run(60)
    assert shell.data["sg.id"] == founder["id"] and shell.data["sg.epoch"] == "2" and "sg.token" not in shell.data
    founder["epoch"] = 3
    shell.reset()
    await world.run(60)
    assert [b["epoch"] for *_, b in calls(world, "/v1/check-in", shell)][-2:] == [2, 3], "no second check-in after a new epoch"
    assert "Spriglet #1 ♂" in words(shell), words(shell)


async def test_claim_reply_lost_then_reset():
    world, server = make()
    frog, server.script = server.frog(pending=True), [("/v1/claim", "lost", "")]
    server.frog(pending=True)
    shell = blank_frog(world)
    await world.run(12)
    assert "sg.id" not in shell.data
    shell.reset()
    await world.run(60)
    assert shell.data.get("sg.id") == frog["id"] and len(calls(world, "/v1/claim")) == 2 and "sg.blank" not in shell.data


async def test_two_blanks_at_once():
    world, server = make()
    a, b = server.frog(pending=True), server.frog(pending=True)
    shells = [blank_frog(world), blank_frog(world)]
    await world.run(60)
    assert {s.data["sg.id"] for s in shells} == {a["id"], b["id"]}
    # Only one is waiting: the other stays blank and does not poll
    world, server = make()
    server.frog(pending=True)
    shells = [blank_frog(world), blank_frog(world)]
    await world.run(DAY)
    assert sum("sg.id" in s.data for s in shells) == 1 and len(calls(world, "/v1/claim")) <= 3, len(calls(world, "/v1/claim"))
    empty = next(s for s in shells if "sg.id" not in s.data)
    assert "Nobody is waiting" in words(empty)
    late = server.frog(pending=True)
    empty.touch(PLAYER)
    await world.run(60)
    assert empty.data["sg.id"] == late["id"]


async def test_claim_limit_is_left_alone():
    world, server = make()
    server.script = [("/v1/claim", 429, {"code": "CLAIM_LIMIT", "resets_at": server.now + 3600 if hasattr(server, "world") else 0})]
    shell = blank_frog(world)
    await world.run(60)
    for _ in range(20):
        shell.touch(PLAYER)
        await world.run(60)
    assert len(calls(world, "/v1/claim")) == 1, "asked again before resets_at"
    await world.run(3600)
    assert len(calls(world, "/v1/claim")) == 2


async def test_two_places():
    world, server = make()
    home = house(world)
    frogs = [living(world, server.frog(sex), pos=(9.0 + n, 11.0, 20.0)) for n, sex in enumerate("mfm")]
    kid = living(world, server.frog("f", "kid"), pos=(8.0, 11.0, 20.0))
    await world.run(200)
    held = places(home)
    assert len(held) == 2 and sorted(v[0] for v in held.values()) == ["0", "1"] and kid.data["sg.id"] not in held, held
    out = [f for f in frogs if f.data["sg.id"] not in held]
    assert len(out) == 1 and "sg.home" not in out[0].data and "I need a home" in words(out[0]) and "sg.home" not in kid.data
    third = out[0]
    assert not third.anims["sg_eyes"][0], "his eyes are open"
    server.frogs[third.data["sg.id"]]["hunger"] = 40.0
    item(world, "jar|worm|20", pos=(10.0, 13.0, 20.0))
    treat = item(world, "treat|moth", pos=third.pos)
    await world.run(60)
    assert not calls(world, "/v1/gift", third) and not treat.alive, "a frog who is awake takes the treat"
    await press(world, third)
    assert third.dialogs[-1][1] == ["Status", "More"], third.dialogs[-1]
    # He does not check in while he sleeps, so the server does not make him hungry
    before = len(calls(world, "/v1/check-in", third))
    await world.run(DAY)
    assert len(calls(world, "/v1/check-in", third)) == before, "checked in while asleep"
    # He keeps his place through every kind of reset
    home.reset()
    for f in frogs:
        f.reset()
    await world.run(130)
    assert places(home) == held
    home.rez()
    await world.run(300)
    assert places(home) == held and all(f.data["sg.home"] == home.data["home.id"] for f in frogs if f is not third)


async def test_make_room_after_seven_days():
    world, server = make()
    home = house(world)
    a, b = living(world, server.frog(), pos=(9.0, 11.0, 20.0)), living(world, server.frog("f"), pos=(11.0, 11.0, 20.0))
    await world.run(30)
    c = living(world, server.frog(), pos=(12.0, 11.0, 20.0))
    start = world.now
    await world.skip(6 * DAY)
    await press(world, home, "Make room")
    assert home.dialogs[-1][1] == ["Back"] and "in 1 days" in home.dialogs[-1][0], home.dialogs[-1]
    world.chat(None, home.dialogs[-1][2], "Free 1", None, PLAYER)  # typed on the channel, without a button
    await world.run(5)
    assert len(places(home)) == 2, "freed on day 6"
    since = {k: v[1] for k, v in places(home).items()}
    home.reset()
    await world.run(100)
    home.rez()
    await world.run(100)
    assert {k: v[1] for k, v in places(home).items()} == since, "the clock started again"
    await world.skip(start + 7 * DAY + 60 - world.now)
    await press(world, home)
    assert "can make room" in home.dialogs[-1][0], home.dialogs[-1]
    mine = places(home)[a.data["sg.id"]][0]
    await press(world, home, "Make room", f"Free {int(mine) + 1}")
    await world.run(130)
    assert set(places(home)) == {b.data["sg.id"], c.data["sg.id"]} and "I need a home" in words(a) and "need" not in words(c), words(a)
    # Let go on the first day: the place stays taken
    await press(world, c, "More", "Let go", "Goodbye")
    await world.run(60)
    assert not c.alive and c.data == {} and len(places(home)) == 2, "one house could serve a new frog every day"
    await world.skip(7 * DAY)
    number = next(int(v[0]) + 1 for k, v in places(home).items() if k != b.data["sg.id"])
    await press(world, home, "Make room", f"Free {number}")
    await world.run(100)
    assert set(places(home)) == {b.data["sg.id"], a.data["sg.id"]}, places(home)


async def test_one_place_is_enough():
    world, server = make()
    first = house(world)
    frog = living(world, server.frog(trust=0))
    await world.run(30)
    second = house(world, pos=(10.0, 6.0, 20.60095))
    for _ in range(5):
        frog.reset()
        await world.run(200)
    frog.rez()
    await world.run(300)
    assert len(places(first)) == 1 and not places(second)
    # Carried to another house, out of reach of the first: he moves there, and the old place stays for its 7 days
    second.pos = (100.0, 100.0, 20.60095)
    frog.rez((100.0, 104.0, 20.0))
    await world.run(300)
    assert set(places(second)) == {frog.data["sg.id"]} and frog.data["sg.home"] == second.data["home.id"] and frog.data["sg.in"] == "in"
    assert frog.pos[0] > 95, "walked home across the region"
    second.alive = False
    frog.rez((10.0, 11.0, 20.0))
    await world.run(400)
    assert frog.data["sg.home"] == first.data["home.id"] and len(places(first)) == 1


async def test_shy_goes_in_and_a_friend_comes_out():
    world, server = make()
    home, frog = house(world), living(world, server.frog(trust=9), pos=(10.0, 10.0, 20.17))
    await world.run(30)
    frog.event("sensor", 1, only="sg.life")
    assert floor(frog) == (10.04, 14.24), frog.pos
    door = home.places["sg_door"][29]
    for _ in range(3):
        frog.reset()
        await world.run(100)
        frog.event("sensor", 1, only="sg.life")
    await world.run(600)
    assert floor(frog) == (10.04, 14.24) and frog.hops == 0 and len(frog.jumps) == 1, (frog.pos, frog.hops, frog.jumps)
    item(world, "treat|cricket", pos=(10.0, 13.0, 20.0))
    await world.run(60)
    assert frog.state()["level"] == "2" and frog.data["sg.in"] == "out" and len(frog.jumps) == 2 and round(frog.jumps[1][0], 2) == 10.99, frog.jumps
    await world.run(300)
    assert home.places["sg_door"][29] != door, "the door did not open further"
    for _ in range(300):
        await world.run(2)
    assert frog.hops > 3 and len(frog.jumps) == 2
    # Dragged out while shy: his owner wins. After a rez he goes in again
    frog = living(world, server.frog("f", trust=0), pos=(9.0, 11.0, 20.17))
    await world.run(60)
    while frog.scripts["sg.life"].gNext != 0:
        await world.run(0.1)
    frog.pos = (13.0, 13.0, frog.pos[2])
    await world.run(300)
    frog.reset()
    await world.run(300)
    assert floor(frog) == (13.0, 13.0) and frog.data["sg.in"] == "out", frog.pos
    frog.rez((12.0, 12.0, 20.17))
    await world.run(100)
    assert frog.data["sg.in"] == "in" and frog.pos[0] < 11


async def test_feed_takes_exactly_one_meal():
    for lost_reply, lost_words in ((None, None), ("lost", None), (499, None), (None, "MEAL"), (None, "ATE"), (None, "FEED"), ("lost", "ATE")):
        world, server = make()
        home, f = house(world), server.frog(hunger=70.0)
        frog = living(world, f)
        item(world, "jar|cricket|20", pos=(10.0, 13.0, 20.0))
        await world.run(60)
        if lost_reply:
            server.script = [("/v1/gift", lost_reply, "")] * 2
        gone = []

        def lose(_sender, text):
            if lost_words and text.startswith(f"SG1|{lost_words}") and not gone:
                gone.append(text)
                return True
        world.lose = lose
        await press(world, frog, "Feed")
        frog.reset()
        await world.run(300)
        want = 0 if lost_words == "FEED" else 1
        assert meals(home) == 20 - want and len(f.get("log", [])) == want and f["trust"] == 10 + want, (lost_reply, lost_words, home.data, f.get("log"))
        assert not want or f["log"][0][0] == "food" and int(frog.state()["hunger"]) > 95
        assert not [k for k in home.data if k.startswith("home.m.")]
    # An empty bowl, a full day
    world, server = make()
    home, f = house(world), server.frog()
    frog = living(world, f)
    await world.run(30)
    await press(world, frog, "Feed")
    assert "bowl is empty" in words(frog).replace("\n", " ") and not calls(world, "/v1/gift"), words(frog)
    item(world, "jar|cricket|20", pos=(10.0, 13.0, 20.0))
    await world.run(30)
    for _ in range(4):
        await press(world, frog, "Feed")
        await world.run(20)
    assert meals(home) == 16 and f["trust"] == 13 and f["log"][-1] == ("food", "cricket", "DAILY_LIMIT")


async def test_bowl_wastes_nothing():
    world, server = make()
    home = house(world)
    mine = server.frog(hunger=52.0)
    frog = living(world, mine)
    little = server.frog("f", "kid", hunger=30.0)
    small = living(world, little, pos=(12.0, 11.0, 20.0))
    away = server.frog("f", hunger=20.0)  # lives elsewhere
    guest = living(world, away, pos=(12.0, 12.0, 20.0), data={"sg.home": "elsewhere", "sg.near": str(int(world.now) + 10 ** 7)})
    server.script = [("/v1/gift", "lost", ""), ("/v1/gift", 503, ""), ("/v1/gift", "lost", "")]
    luck = random.Random(1)
    world.lose = lambda _sender, text: text.startswith(("SG1|ATE", "SG1|MEAL", "SG1|TAKEN", "SG1|JAR")) and luck.random() < 0.5
    jar = item(world, "jar|cricket|20", pos=(10.0, 13.0, 20.0))
    await world.run(1200)
    assert not jar.alive
    await world.run(3 * DAY)
    eaten = sum(len(f.get("log", [])) for f in (mine, little))
    assert meals(home) == 20 - eaten and 2 <= eaten <= 6 and "log" not in away, (meals(home), eaten)
    assert mine["trust"] == 10 and all(k == "meal" for f in (mine, little) for k, *_ in f["log"])
    assert calls(world, "/v1/check-in", guest)


async def test_one_gift_one_frog():
    world, server = make()
    house(world)
    near, far = living(world, server.frog(), pos=(11.0, 10.0, 20.0)), living(world, server.frog(), pos=(15.0, 10.0, 20.0))
    await world.run(30)
    bug = item(world, "treat|moth")
    await world.run(6)
    assert not bug.alive and len(calls(world, "/v1/gift")) == 1 and calls(world, "/v1/gift")[0][1] is near
    assert near.state()["trust"] == "11" and far.state()["trust"] == "10" and "sg.gift" not in near.data
    line = words(near).replace("\n", " ")
    assert "MOTH" in line and near.texts["sg_leaf"] and not near.texts["sg_eyes"], near.texts
    near.choose(near.dialogs[-1][1][0])
    await world.run(3)
    assert "I would hug it" in words(near).replace("\n", " "), words(near)
    await world.run(30)
    assert "Spriglet #1" in words(near) and not near.texts["sg_leaf"], near.texts


async def test_gift_reply_lost():
    world, server = make()
    house(world)
    f = server.frog()
    frog = living(world, f)
    server.script = [("/v1/gift", "lost", ""), ("/v1/gift", 502, "<html>")]
    await world.run(20)
    hat = item(world, "wear|strawberry_hat")
    await world.run(20)
    assert hat.alive
    frog.reset()
    await world.run(150)
    sent = calls(world, "/v1/gift")
    assert not hat.alive and len({b["request_id"] for *_, b in sent}) == 1 and f["trust"] == 11 and len(f["log"]) == 1, sent


async def test_what_he_does_not_need_stays():
    world, server = make()
    house(world)
    f = server.frog()
    frog = living(world, f)
    await world.run(20)
    item(world, "wear|garden_hat")
    await world.run(20)
    hat = item(world, "wear|garden_hat")
    await world.run(300)
    assert hat.alive and "already has" in hat.text and len(calls(world, "/v1/gift")) == 2, hat.text
    for _ in range(2):
        item(world, "treat|worm")
        await world.run(30)
    bug, soup = item(world, "treat|worm"), None
    lost = []

    def lose(_sender, text):
        if text.startswith("SG1|KEEP") and len(lost) < 2:
            lost.append(text)
            return True
    world.lose = lose
    before = len(calls(world, "/v1/gift"))
    await world.run(300)
    assert len(lost) == 2 and bug.alive and "enough treats" in bug.text and len(calls(world, "/v1/gift")) == before + 1, bug.text
    soup = item(world, "food|soup")
    await world.run(30)
    assert not soup.alive and f["trust"] == 13, "soup is always used up"
    await world.run(DAY)
    bug.touch(PLAYER)
    await world.run(30)
    assert not bug.alive and f["trust"] == 14


async def test_clothes_and_lost_wear():
    world, server = make()
    house(world)
    f = server.frog()
    frog = living(world, f)
    await world.run(20)
    for code in ("ducky_hat", "propeller_cap"):
        item(world, "wear|" + code)
        await world.run(30)
    assert frog.state()["wearing"] == "propeller_cap" and frog.state()["wardrobe"] == "ducky_hat,propeller_cap", frog.state()
    assert frog.faces["sg_wear"][5][18][1] == 1 and frog.scripts["sg.life"].gJumpyEnds > world.now
    server.script = [("/v1/wear", "lost", "")]
    await press(world, frog, "Clothes", "Ducky")
    frog.reset()
    await world.run(100)
    assert f["wearing"] == "ducky_hat" and f["trust"] == 13 and frog.state()["wearing"] == "ducky_hat" and "sg.wear" not in frog.data
    assert len({b["request_id"] for *_, b in calls(world, "/v1/wear")}) == 1 and frog.faces["sg_wear"][2][18][1] == 1
    await press(world, frog, "Clothes", "Take off")
    assert frog.state()["wearing"] == "" and tuple(frog.places["sg_wear"][7]) == (0.01, 0.01, 0.01)


def shown(frog):
    """(link, face) -> texture, tint, alpha mode, full bright, for every visible face."""
    out = {}
    for link, faces in frog.faces.items():
        for side, f in faces.items():
            if f.get(18) and f[18][1] > 0 and 17 in f:
                out[link, side] = (f[17][0], [round(c, 4) for c in f[18][0]], f[38][0], bool(f.get(20, [0])[0]))
    return out


async def test_look_is_the_mesh_kit():
    table, layout, _ = load_kit()
    names = {"none": 0, "blend": 1, "mask 128": 2}
    blank = "5748decc-f629-461c-9a36-a35a221fe21f"
    world, _ = make()
    frog = Thing(world, FROG, CREATOR, links=PARTS)
    await world.run(5)
    looks = [{g: n % len(table[g]) + 1 for g in GENES if g != "VO"} for n in range(8)] + [
        {**{g: 1 for g in GENES if g != "VO"}, "EC": ec, "PU": pu} for ec in range(1, 9) for pu in range(1, 5)]
    for stage, scale in (("jelly", 0.46), ("baby", 0.60), ("kid", 0.78), ("adult", 1.0), ("adult girl", 0.94)):
        for number, look in enumerate(looks):
            name = stage.split()[0]
            hat = ["", *CLOTHES][number % 7]
            world.chat(None, 7340, f"demo {name} {'f' if 'girl' in stage else 'm'} " + " ".join(f"{g}{n:02}" for g, n in look.items()) + " " + hat, None, CREATOR)
            await world.run(1 if number else 40)  # after the pop he says a line
            pick = {g: table[g][f"{g}{n:02}"] for g, n in look.items()}
            young, wanted = name in ("jelly", "baby"), {}
            for link, faces in table["faces"].items():
                for side, face in enumerate(faces):
                    rule = face.get("shown_when", "")
                    if (link in ("sg_young", "sg_leaf") and not young or link == "sg_leaf" and side == 1 or link in ("sg_arm_l", "sg_arm_r") and name == "jelly" or link == "sg_tail" and young
                            or link == "sg_body" and side > 4 and name == "jelly" or link == "sg_wear" and (name == "jelly" or not hat or CLOTHES.index(hat) != side)
                            or rule == "jelly" and name != "jelly" or rule in ("FT", "TL") and pick[rule]["face"] != side
                            or rule == "ES" and side not in (pick["ES"]["eye_face"], pick["ES"]["lid_face"])
                            or face["texture"] == "GL body_glitter" and (look["GL"] == 1 or name == "jelly")):
                        continue
                    parts, tint = face["texture"].split(" "), face["tint"]
                    texture = pick[parts[0]][parts[1]] if len(parts) == 2 else face["texture"]
                    if parts[0] == "PT" and name == "jelly":
                        texture = "pattern_clear"
                    tint = pick[tint.split()[0]][tint.split()[1]] if isinstance(tint, str) else tint
                    wanted[link, side] = (blank if texture == "blank" else texture, [round(float(c), 4) for c in tint], names[face["alpha_mode"]], face.get("fullbright", False))
            got = shown(frog)
            assert got == wanted, (stage, look, {k: (got.get(k), wanted.get(k)) for k in got.keys() | wanted.keys() if got.get(k) != wanted.get(k)})
            cell = frog.faces["sg_eyes"][pick["ES"]["eye_face"]][17]
            offset = table["eye_cells"]["offset_by_EC_PU"][f"EC{look['EC']:02}_PU{look['PU']:02}"]
            assert tuple(cell[1])[:2] == (0.25, 0.25) and list(cell[2])[:2] == offset, (look, cell)
            lid = frog.faces["sg_eyes"][pick["ES"]["lid_face"]][17]
            if name == "jelly":
                assert list(lid[2])[:2] == [-0.4375, -0.375] and not frog.anims["sg_eyes"][0], "not asleep"  # frame 24
            assert bool(frog.anims["sg_young"][0]) == young
        await world.run(30)

        async def rest():
            while frog.scripts["sg.life"].gNext != 0:
                await world.run(0.1)
        await rest()
        for part, there in layout["links"].items():
            place = frog.places[part]
            if part in ("sg_young", "sg_leaf") and not young or part == "sg_wear" and (name == "jelly" or not hat):
                assert tuple(place[7]) == (0.01, 0.01, 0.01) and tuple(place[33]) == (0, 0, 0), (stage, part, place)  # specks, for land impact
                continue
            if name == "jelly" and part in ("sg_arm_l", "sg_arm_r") or young and part == "sg_tail":
                continue
            there = layout["baby_sg_young"] if part == "sg_young" and name == "baby" else there
            assert all(abs(a - b * scale) < 1e-4 for a, b in zip(place[7], there["size"])), (stage, part, place)
            assert part == "sg_body" or all(abs(a - b * scale) < 1e-4 for a, b in zip(place[33], there["offset"])), (stage, part, place)
        # The speech bubble
        talk = layout["talk"]
        frog.event("link_message", 1, 7340219, "TALK|1", NULL)
        await world.run(1)
        await rest()
        place, height = frog.places["sg_leaf"], talk["offset_with_hat" if hat and name != "jelly" else "offset"][2]
        assert ("sg_leaf", 1) in shown(frog) and ("sg_leaf", 0) not in shown(frog)
        assert list(place[7]) == talk["size"] and abs(place[33][2] - (scale * (height - talk["rise"]) + talk["rise"])) < 1e-4, (stage, place)
        assert [round(n, 5) for n in place[29]] == talk["rotation"], place
        frog.event("link_message", 1, 7340219, "TALK|0", NULL)
        await world.run(1)
        await rest()
        assert ("sg_leaf", 1) not in shown(frog) and (("sg_leaf", 0) in shown(frog)) == young


async def test_moods_through_the_eyelids():
    world, server = make()
    house(world)
    frog = living(world, server.frog())
    await world.run(20)

    def lid():
        if frog.anims["sg_eyes"][0]:
            return "blink"
        x, y = list(frog.faces["sg_eyes"][3][17][2])[:2]
        return round((x + 0.4375) * 8 + 8 * (0.375 - y) * 4)
    assert lid() == "blink"
    item(world, "wear|strawberry_hat")
    await world.run(6)
    assert lid() == 25, lid()  # happy
    await world.run(15)
    assert lid() == "blink"
    item(world, "food|soup")
    await world.run(6)
    assert lid() == 26, lid()  # full and sleepy
    await world.run(25)
    assert lid() == "blink"
    frog = living(world, server.frog(trust=0))  # shy
    await world.run(20)
    seen = set()
    for _ in range(30):
        await world.run(2)
        seen.add(lid())
    assert seen == {"blink", 30}, seen


async def test_no_line_twice_in_ten():
    world, server = make()
    house(world)
    for trust, level in ((0, 0), (3, 1), (10, 2), (25, 3), (50, 4)):
        f = server.frog(trust=trust)
        frog = living(world, f)
        await world.run(20)
        for kind, code in (("treat", "worm"), ("wear", "garden_hat"), ("food", "cricket")):
            said = []
            for _ in range(25):
                frog.dialogs.clear()
                frog.event("link_message", 1, 7340219, f"GIFT|1|{kind}|{code}|", NULL, only="sg.menu")
                await world.run(20)
                assert len(frog.dialogs) == 1 and len(frog.dialogs[0][1]) == 2
                said.append(frog.dialogs[0][0].strip().removeprefix("Alex! "))
            for i, line in enumerate(said):
                assert line not in said[max(0, i - 10):i], f"level {level} {kind}: {line}"
        frog.dialogs.clear()
        frog.event("link_message", 1, 7340219, "GIFT|0|meal|cricket|", NULL, only="sg.menu")
        await world.run(2)
        assert not frog.dialogs, "talked about a meal from the bowl"
        frog.alive = False
        for k in [k for k in world.things[0].data if k.startswith("home.p.")]:
            world.things[0].data.pop(k)


async def pair(world, server):
    house(world)
    a, b = living(world, server.frog("m"), pos=(9.0, 11.0, 20.0)), living(world, server.frog("f"), pos=(11.0, 11.0, 20.0))
    await world.run(5)
    living(world, server.frog("f"))  # without a place
    living(world, server.frog("f", "kid"))
    await world.run(90)
    a.touch(PLAYER)
    await world.run(1)
    a.choose("Breed")
    await world.run(10)
    assert a.dialogs[-1][1] == ["1"], a.dialogs[-1]
    a.choose("1")
    await world.run(1)
    return a, b


async def test_breed_and_send_again():
    world, server = make()
    post = await open_spot(world, server, "sg.post")
    a, b = await pair(world, server)
    server.script = [("/v1/breed", 499, ""), ("/v1/breed", 422, {"code": "PARTNER_NOT_PRESENT"}), ("/v1/breed", 409, {"code": "LEASE_REQUIRED"}), ("/v1/post/next", "lost", "")]
    a.choose("Yes")
    await world.run(5)
    assert a.data["sg.breed"].split("|")[0] == calls(world, "/v1/breed")[0][3]["request_id"]
    a.reset()
    await world.run(120)
    sent = calls(world, "/v1/breed")
    assert len(sent) == 4 and len({b["request_id"] for *_, b in sent}) == 1 and "sg.breed" not in a.data and len(server.children) == 1, sent
    await world.run(900)
    assert world.given.count((PLAYER, "Blank frog")) == 1, world.given
    await press(world, a, "More", "Send baby")
    await world.run(60)
    assert world.given.count((PLAYER, "Blank frog")) == 2, world.given
    post.touch(PLAYER)
    await world.run(60)
    assert world.given.count((PLAYER, "Blank frog")) == 3
    shell = blank_frog(world)
    await world.run(60)
    child = next(iter(server.children.values()))
    assert shell.data.get("sg.id") == child["id"]
    await world.run(2000)
    assert a.data.get("sg.und", "") == "" and world.given.count((PLAYER, "Blank frog")) == 3


async def test_no_baby_while_shy():
    world, server = make()
    home = house(world)
    a, b = living(world, server.frog("m"), pos=(9.0, 11.0, 20.0)), living(world, server.frog("f", trust=4), pos=(11.0, 11.0, 20.0))
    await world.run(60)
    await press(world, b)
    assert "Breed" not in b.dialogs[-1][1], "offered while shy"
    world.chat(None, b.dialogs[-1][2], "Breed", None, PLAYER)
    await world.run(2)
    assert "too shy" in words(b).replace("\n", " "), words(b)
    await press(world, a, "Breed")
    await world.run(8)
    assert any("no partner near me" in t for t in a.said) and not calls(world, "/v1/breed"), a.said
    # The server has the last word
    for shy, line in (([a], "I am too shy"), ([b], "The other one is too shy"), ([a, b], "We are both too shy")):
        server.script = [("/v1/breed", 422, {"code": "NOT_TAME", "animal_ids": [f.data["sg.id"] for f in shy]})]
        a.event("link_message", 1, 7340218, "BREED|" + b.data["sg.id"], NULL, only="sg.net")
        await world.run(6)
        assert line in words(a).replace("\n", " ") and "sg.breed" not in a.data, words(a)
        await world.run(20)
    # Out of reach of his home
    b_ = server.frogs[b.data["sg.id"]]
    b_["trust"] = 10
    world.chat(None, 7340, "checkin", None, PLAYER)
    await world.run(30)
    home.alive = False
    await world.run(300)
    await press(world, a)
    assert "Breed" not in a.dialogs[-1][1], "offered without a home nearby"


async def test_refusals():
    world, server = make()
    a, _ = await pair(world, server)
    server.script = [("/v1/breed", 422, {"code": "NOT_ELIGIBLE", "reasons": ["SAME_SEX", "ON_COOLDOWN"]})]
    a.choose("Yes")
    await world.run(10)
    assert "sg.breed" not in a.data and any("a boy and a girl; one of us is still resting" in t for t in a.said), a.said
    for code, status, more in (("INSTANCE_REVOKED", 410, 0), ("UNAUTHENTICATED", 401, 0), ("EPOCH_AHEAD", 409, 0), ("WRONG_GRID", 403, 0),
                               ("BAD_REQUEST", 400, 0), ("FROZEN", 423, 1), ("STALE_INSTANCE", 409, 1)):
        world, server = make()
        living(world, server.frog(stage="kid"))
        server.script = [("/v1/check-in", status, {"code": code, "field": "x"})]
        await world.run(1700)
        assert len(calls(world, "/v1/check-in")) == 1, code
        await world.run(1900)
        assert len(calls(world, "/v1/check-in")) == 1 + more, code


async def test_let_go():
    for how in ("", "lost"):
        world, server = make()
        house(world)
        f = server.frog()
        frog = living(world, f)
        await world.run(30)
        await press(world, frog, "More", "Let go", "Stay!")
        assert not calls(world, "/v1/release")
        if how:
            server.script = [("/v1/release", "lost", "")]
        await press(world, frog, "More", "Let go", "Goodbye")
        if how:
            frog.reset()
        await world.run(100)
        assert f["gone"] and not frog.alive and frog.data == {} and len({b["request_id"] for *_, b in calls(world, "/v1/release")}) == 1


async def test_worm_too_early_in_time_too_late():
    world, server = make()
    spot = await open_spot(world, server)
    for worn in (None, {"creator": OTHER}, {"name": "Stick"}):  # none, a copy by somebody else, a wrong name
        if worn:
            wear_stick(world, **worn)
        spot.touch(PLAYER)
        await world.run(3)
        assert spot.said[-1] == "You need a worm stick. It comes with your free home from the Coin shop." and not calls(world, "/v1/spot/quota"), spot.said
    wear_stick(world)
    stick = world.worn[PLAYER][0]
    await world.run(1)
    spot.touch(PLAYER)
    await world.run(0.1)
    assert stick.particles == 1 and spot.faces["sg_spot_worm"][0][18][1] == 1, "no cord"
    assert await until(world, spot, HIDDEN) and not spot.dialogs[1:], "a menu before the catch"
    spot.touch(PLAYER)
    await world.run(0.5)
    assert "Too early" in spot.said[-1] and spot.scripts["sg.catch"].gGame == HIDDEN, spot.said
    assert await until(world, spot, UP) and spot.faces["sg_spot_eyes"][0][18][1] == 1
    spot.touch(OTHER)
    await world.run(0.1)
    assert "Somebody else" in spot.said[-1]
    assert await until(world, spot, LATE) and await until(world, spot, HIDDEN) and "Too late" in spot.said[-1], spot.said
    await world.run(60)
    assert not calls(world, "/v1/spot/catch") and spot.scripts["sg.catch"].gGame == 0 and stick.stopped, "a miss costs something"
    await catch(world, spot)
    assert world.given == [(PLAYER, "Blank frog")] and len(server.caught) == 1 and stick.stopped, world.given
    # A tap in the moment after the eyes went down still counts
    spot.touch(PLAYER)
    assert await until(world, spot, LATE)
    spot.touch(PLAYER)
    await world.run(8)
    assert len(server.caught) == 2


async def test_frog_bug_and_coin():
    world, server = make()
    spot = await open_spot(world, server)
    wear_stick(world)
    for n in range(2):
        await catch(world, spot)
    assert world.given == [(PLAYER, "Blank frog")] * 2
    server.bites = ["coin", "bug", "coin", "bug", "bug", "coin"]
    spot.touch(PLAYER)
    assert await until(world, spot, UP)
    spot.touch(PLAYER)
    assert await until(world, spot, 6) and spot.faces["sg_spot_coin"][0][18][1] == 1, "no coin to see"
    await world.run(5)
    assert spot.faces["sg_spot_coin"][0][18][1] == 0 and "You have 5." in spot.said[-1] and len(world.given) == 2, spot.said[-1]
    # Lost reply and a reset: one catch, handed over once
    server.script = [("/v1/spot/catch", "lost", "")]
    await catch(world, spot)
    spot.reset()
    await world.run(120)
    assert world.given[2:] == [(PLAYER, named("moth"))] and len(server.caught) == 4 and not [k for k in spot.data if k.startswith("spot.c.")], world.given
    for _ in range(4):
        await catch(world, spot)
    assert len(server.caught) == 8 and server.coins[str(PLAYER)] == 15
    before = len(calls(world, "/v1/spot/catch"))
    spot.touch(PLAYER)
    await world.run(20)
    assert "Nothing bites" in spot.said[-1] and "Come back in" in spot.said[-1] and len(calls(world, "/v1/spot/catch")) == before, spot.said[-1]
    # Frogs that nobody put down, and a new week
    await world.run(8 * DAY)
    for f in server.caught.values():
        f["at"] = server.now if f["got"] != "frog" else f["at"]
    spot.touch(PLAYER)
    await world.run(20)
    assert "Wake up your frogs first" in spot.said[-1], spot.said[-1]


async def test_young_account():
    world, server = make()
    spot = await open_spot(world, server)
    today = datetime.datetime.fromtimestamp(world.now, datetime.timezone.utc).date()
    for who, days, frogs in ((PLAYER, 29, False), (OTHER, 30, True)):
        world.ages[who] = str(today - datetime.timedelta(days))
        wear_stick(world, who)
        await catch(world, spot, who)
        assert calls(world, "/v1/spot/catch")[-1][3]["frogs"] is frogs and (list(server.caught.values())[-1]["got"] == "frog") == frogs
    assert any("yours is 29 days old" in t for t in spot.said)
    day = spot.scripts["sg.catch"].day
    for n in range(0, 60000, 97):
        result = day(str(datetime.date(1970, 1, 1) + datetime.timedelta(n)))
        assert (await result if asyncio.iscoroutine(result) else result) == n


GLIDING = 2


async def drop(world, claw, hit):
    """Waits until the claw is above a gift, or far from one, and touches."""
    script = claw.scripts["sg.claw"]
    assert await until(world, claw, GLIDING), claw.said[-3:]
    for _ in range(1000):
        near = min(abs(script.gAt - g) for g in (0.22, 0.57, 0.95))
        if (near < 0.03) if hit else (near > 0.11):
            break
        await world.run(0.05)
    claw.touch(PLAYER)
    await world.run(1.3)


async def test_claw():
    world, server = make()
    claw = await open_spot(world, server, "sg.claw")
    me = str(PLAYER)
    claw.touch(PLAYER)
    await world.run(5)
    assert "need more coins" in claw.said[-1] and not calls(world, "/v1/claw/play") and any("a bug 50%" in t for t in claw.said), claw.said
    server.coins[me] = 20
    # A hit at the second try. Nobody else can touch the claw
    claw.touch(PLAYER)
    await drop(world, claw, False)
    assert "Tries left: 2" in claw.said[-1], claw.said[-1]
    claw.touch(OTHER)
    await world.run(0.5)
    assert "Somebody is playing" in claw.said[-1]
    await drop(world, claw, True)
    assert await until(world, claw, 5) and claw.places["sg_prize"][33][2] > 0, "the prize does not hang on the claw"
    await world.run(5)
    assert claw.places["sg_prize"][33] == (0.48392, -0.11567, -0.71929) and claw.faces["sg_prize"][1][18][1] == 1
    assert calls(world, "/v1/claw/play")[-1][3]["hit"] is True and world.given == [(PLAYER, named("soup"))] and server.coins[me] == 15, world.given
    # Three misses still give a bug
    claw.touch(PLAYER)
    for _ in range(3):
        await drop(world, claw, False)
    await world.run(5)
    assert calls(world, "/v1/claw/play")[-1][3]["hit"] is False and world.given[1:] == [(PLAYER, named("worm"))] and server.coins[me] == 10
    assert [f for f, face in claw.faces["sg_prize"].items() if face[18][1] == 1] == [0], claw.faces["sg_prize"]
    # Lost replies and resets: paid once, one prize
    for prize, fault in (("ducky_hat", "lost"), ("garden_hat", 503)):
        server.prize, server.script, before = prize, [("/v1/claw/play", fault, "")] * 2, len(world.given)
        claw.touch(PLAYER)
        await drop(world, claw, True)
        await world.run(4)
        claw.touch(PLAYER)
        await world.run(2)
        assert "still on its way" in claw.said[-1], claw.said[-1]
        claw.reset()
        await world.run(200)
        claw.reset()
        await world.run(200)
        assert world.given[before:] == [(PLAYER, named(prize))] and not [k for k in claw.data if k.startswith("claw.p.")], world.given
    assert server.coins[me] == 0 and len(server.games) == 4
    # Time limit, and coins that are gone by the time he pays
    server.coins[me] = 5
    claw.touch(PLAYER)
    await world.run(70)
    assert claw.scripts["sg.claw"].gGame == 0 and "No coins were taken" in claw.said[-1] and server.coins[me] == 5
    claw.touch(PLAYER)
    assert await until(world, claw, GLIDING)
    server.coins[me] = 1
    await drop(world, claw, True)
    await world.run(5)
    assert "You have 1 coins and need 5" in claw.said[-1] and len(world.given) == 4 and server.coins[me] == 1
    # Both simple hats won: the coins come back
    server.coins[me], server.prize = 5, "coins"
    claw.touch(PLAYER)
    await drop(world, claw, True)
    await world.run(5)
    assert "5 coins came back" in claw.said[-1] and len(world.given) == 4 and server.coins[me] == 5 and not [k for k in claw.data if k.startswith("claw.p.")]


async def test_coin_shop():
    world, server = make()
    shop = await open_spot(world, server, "sg.shop")
    me = str(PLAYER)
    # The first home is free. A lost reply and resets still give exactly one
    await press(world, shop, "Home")
    text, buttons, _ = shop.dialogs[-1]
    assert "You have 0 frog coins" in text and "worm stick: free" in text and "Worm stick" not in buttons, (text, buttons)
    server.script = [("/v1/shop/buy", "lost", ""), ("/v1/shop/buy", 503, "")]
    shop.choose("Get a home", PLAYER)
    await world.run(5)
    shop.touch(PLAYER)
    await world.run(2)
    assert "still on its way" in shop.said[-1] and not world.given, shop.said[-1]
    for _ in range(2):
        shop.reset()
        await world.run(200)
    assert world.given == [(PLAYER, named("home"))] and len(server.bought) == 1 and not [k for k in shop.data if k.startswith("shop.p.")], world.given
    # The next one costs coins, and now there is a free worm stick
    await press(world, shop, "Home", "Get a home")
    assert any("worm stick: 300 coins" in d[0] for d in shop.dialogs) and "You have 0 coins and need 300. Nothing was taken" in shop.said[-1], shop.said[-1]
    calls_before = len(calls(world, "/v1/shop/buy"))
    await press(world, shop, "Home", "Worm stick")
    assert world.given[1:] == [(PLAYER, "Spriglet worm stick")] and len(calls(world, "/v1/shop/buy")) == calls_before
    # Two guests at once, each with their own coins and menu
    server.coins.update({me: 100, str(OTHER): 30})
    shop.touch(PLAYER)
    shop.touch(OTHER)
    await world.run(6)
    assert "100 frog coins" in shop.dialogs[-2][0] and "30 frog coins" in shop.dialogs[-1][0], shop.dialogs[-2:]
    shop.choose("Food", OTHER)
    shop.choose("Clothes", PLAYER)
    await world.run(1)
    assert all(len(d[0].encode()) <= 512 and all(len(b.encode()) <= 24 for b in d[1]) and len(d[1]) <= 12 for d in shop.dialogs)
    shop.choose("Worms", OTHER)
    shop.choose("Ducky", PLAYER)
    shop.choose("Ducky", PLAYER)  # a double click buys once
    await world.run(6)
    assert sorted(world.given[2:]) == sorted([(OTHER, named("jar_worm")), (PLAYER, named("ducky_hat"))]) and server.coins == {me: 50, str(OTHER): 10}, world.given
    # Somebody without a menu cannot buy
    shop.choose("Garden", Key(str(uuid.UUID(int=9))))
    await world.run(5)
    assert len(world.given) == 4
    # The object is gone when the answer comes: nothing is lost
    shop.choose("Garden", PLAYER)
    await world.run(0.5)
    del shop.inventory[named("garden_hat")]
    await world.run(5)
    assert "I ran out" in shop.said[-1] and len(world.given) == 4 and server.coins[me] == 30, shop.said[-1]
    shop.inventory[named("garden_hat")] = 0x8000
    shop.event("changed", 1)
    await world.run(5)
    assert world.given[4:] == [(PLAYER, named("garden_hat"))] and server.coins[me] == 30, world.given
    server.script = [("/v1/shop/quota", 503, "")]
    shop.touch(PLAYER)
    await world.run(3)
    assert "dreaming" in shop.said[-1], shop.said[-1]


async def test_new_home_is_full_once():
    world, _ = make()
    home = house(world, CREATOR, data={})
    await world.run(5)
    item(world, "jar|worm|20", CREATOR, pos=(10.0, 13.0, 20.0))
    await world.run(30)
    assert meals(home) == 40
    home.rez(owner=PLAYER)  # the maker tried it out, the player still gets a new one
    await world.run(5)
    assert home.data["home.food"] == "cricket|20", home.data
    home.data["home.food"] = "cricket|3"
    for again in (home.reset, home.rez, lambda: home.rez(owner=OTHER), lambda: home.rez(owner=PLAYER)):
        again()
        await world.run(5)
        assert home.data["home.food"] == "cricket|3", home.data
    del home.data["home.food"]
    home.reset()
    await world.run(5)
    assert meals(home) == 0


async def test_artkit():
    world, _ = make()
    files = [f.stem for f in (ALPHA.parents[1] / "art" / "alpha" / "textures").glob("*.png")]
    prim = Thing(world, ["sg.artkit"], CREATOR)
    prim.inventory = {f: 0xE000 for f in files if f != "wear"} | {"Skin.png": 0xE000, "belly": 0x8000}
    del prim.inventory["skin"]
    await world.run(1)
    prim.touch(PLAYER)
    await world.run(1)
    assert len(prim.said) == 1
    prim.touch(CREATOR)
    await world.run(1)
    text = "\n".join(prim.said)
    assert len(re.findall(r'^string T_\w+ = "[0-9a-f-]{36}";$', text, re.M)) == len(files) - 2 and all(len(t) < 1000 for t in prim.said), text
    assert "Missing: wear.png" in text and "Not full permission: belly" in text and "T_WEAR = TEXTURE_BLANK;" in text and "sg.stick" not in text, text


async def test_clock_outage_and_throttle():
    world, server = make()
    server.skew = 5000
    frog = living(world, server.frog(stage="kid"))
    await world.run(20)
    assert len(calls(world, "/v1/check-in")) == 2 and frog.state()["stage"] == "kid"
    world, server = make()
    server.script = [("/v1/check-in", 503, "")] * 9
    frog = living(world, server.frog(stage="kid"))
    await world.run(16000)
    times = [t for t, *_ in calls(world, "/v1/check-in")]
    gaps = [round(b - a) for a, b in zip(times, times[1:])][:8]
    assert all(want <= gap <= want + 3 for gap, want in zip(gaps, [30, 60, 120, 240, 480, 960, 1800, 1800])), gaps
    # A lot at once
    world, server = make()
    house(world)
    f = server.frog()
    frog = living(world, f)
    await world.run(20)
    soups = [item(world, "food|soup") for _ in range(12)]
    await world.run(400)
    times = [t for t, *_ in world.log]
    assert max(sum(t <= u < t + 20 for u in times) for t in times) <= 25 and len(f["log"]) == 12 and not any(s.alive for s in soups)


async def test_group_owner_change_and_strangers():
    world, server = make()
    frog = Thing(world, FROG, NULL, links=PARTS, data={"sg.id": server.frog()["id"], "sg.key": "0", "sg.epoch": "1"})
    await world.run(4000)
    assert not world.log and "group" in words(frog)
    world, server = make()
    home = house(world)
    frog = living(world, server.frog())
    await world.run(20)
    stranger = Thing(world, [], OTHER)
    copycat = Thing(world, [], PLAYER, creator=OTHER)
    for thing in (stranger, copycat):
        for text in ("SG1|ITEM|treat|moth", "SG1|MEAL|cricket|" + "0" * 36 + "|food", "SG1|FULL|" + home.data["home.id"]):
            world.chat(thing, CH, text)
        world.chat(thing, CH, "SG1|GONE|" + frog.data["sg.id"])
    await world.run(10)
    assert not calls(world, "/v1/gift") and frog.data["sg.home"] and len(places(home)) == 1
    frog.touch(OTHER)
    await world.run(2)
    assert not frog.dialogs
    # Given away: the new owner has no home yet, and the old place stays for its 7 days
    frog.rez((12.0, 12.0, 20.0), OTHER)
    await world.run(100)
    assert "sg.home" not in frog.data and "I need a home" in words(frog) and len(places(home)) == 1, frog.data
    new = house(world, OTHER, (14.0, 14.0, 20.60095))
    await world.run(100)
    assert set(places(new)) == {frog.data["sg.id"]}


async def test_operator_enters_the_blank_key():
    world, server = make()
    shell = Thing(world, FROG, CREATOR, name="Blank frog", links=PARTS)
    server.frog(owner=PLAYER, pending=True)
    await world.run(5)
    shell.touch(CREATOR)
    await world.run(1)
    world.chat(None, shell.dialogs[-1][2], BLANK_KEY, None, CREATOR)
    await world.run(300)
    assert shell.data["sg.blank"] == BLANK_KEY and not calls(world, "/v1/claim"), "claimed before he was taken"
    assert not any(BLANK_KEY in t for t in shell.said) and BLANK_KEY not in words(shell)
    shell.rez(owner=PLAYER)
    await world.run(60)
    assert shell.data.get("sg.id") and "sg.blank" not in shell.data


async def test_movement():
    world, server = make()
    house(world, pos=(10.0, 14.0, 20.60095))
    frog = living(world, server.frog(), pos=(10.0, 10.0, 20.17))
    await world.run(200)
    assert frog.hops == 0, "moved with nobody near"
    frog.event("sensor", 1, only="sg.life")
    farthest = 0.0
    for _ in range(900):
        await world.run(2)
        farthest = max(farthest, abs(frog.pos[0] - 10.0), abs(frog.pos[1] - 10.0))
        assert 20.1 < frog.pos[2] < 20.4, frog.pos
    assert frog.hops > 20 and 0.2 < farthest < 1.1 and not frog.jumps, (frog.hops, farthest)
    while frog.scripts["sg.life"].gNext != 0:
        await world.run(0.1)
    frog.pos = (14.0, 12.0, frog.pos[2])
    world.chat(None, 7340, "checkin", None, PLAYER)
    await world.run(5)
    assert abs(frog.pos[0] - 14.0) < 0.6, "snapped back after a person moved him"
    frog.selected = 1
    await world.run(3)
    before = len([p for p in frog.params if p and p[0] == 6])
    await world.run(60)
    assert len([p for p in frog.params if p and p[0] == 6]) == before, "moved while selected"


async def test_missing_links_and_demo():
    for links in ((), ("sg_eyes",), PARTS):
        world, server = make()
        bare = Thing(world, FROG, CREATOR, links=links)
        await world.run(5)
        bare.event("sensor", 1, only="sg.life")
        for stage in ("jelly", "baby", "kid", "adult"):
            world.chat(None, 7340, f"demo {stage} f BC08 PT07 GL04 TL06 FT03 ES03 EC08 PU04 wizard_hat", None, CREATOR)
            await world.run(60)
        assert "Demo ♀" in words(bare) and "home" not in words(bare) and not calls(world, "/v1/gift"), words(bare)
        bare.reset()
        await world.run(5)
        assert "Blank" in words(bare) and "sg.state" not in bare.data, (links, words(bare), bare.data)


def run_one(name):
    try:
        asyncio.run(globals()[name]())
    except Exception as error:
        import traceback
        return "".join(traceback.format_exception(error)[-2:])
    return ""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    tests = [n for n in globals() if n.startswith("test_") and (not sys.argv[1:] or any(a in n for a in sys.argv[1:]))]
    failures = 0
    with ProcessPoolExecutor(min(12, max(1, (os.cpu_count() or 2) // 2))) as pool:  # a test shares nothing with the others
        for name, error in zip(tests, pool.map(run_one, tests)):
            failures += bool(error)
            print("FAIL" if error else "ok  ", name[5:].replace("_", " "), error)
    print(f"{len(tests)} tests, {failures} failed")
    sys.exit(failures > 0)
