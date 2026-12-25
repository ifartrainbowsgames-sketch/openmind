"""Checks the Spriglet LSL scripts without Second Life.

    python spriglet/lsl/tools/check_lsl.py              all scripts in lsl/alpha
    python spriglet/lsl/tools/check_lsl.py FILE...      language checks only, for these files
    python spriglet/lsl/tools/check_lsl.py --self-test  proves that the checker finds mistakes

Language: the server inside the VS Code extension sekkmer.vscode-lsl-lsp parses each script against
Linden Lab's function list and checks types, arity, unknown names and state changes. It also estimates memory.
Contract: message verbs, routes, field names, refusal codes, stages and signatures against the documents.
Mesh kit: tints, textures, alpha modes, face numbers, eye cells, eyelid frames, positions and sizes against art/alpha.
Needs Python 3.11 and node. It does not replace saving the scripts in Second Life.
"""
import base64, hashlib, hmac, json, re, subprocess, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALPHA = ROOT / "lsl" / "alpha"
SPEC = ROOT.parent / "docs" / "spriglet" / "pre-alpha-spec.md"  # sizes and stages
RULES = SPEC.with_name("game-rules-v2.md")  # wins over the spec
README = ALPHA / "README.md"  # the messages between the objects
PROTOCOL = ROOT / "cloud" / "PROTOCOL.md"
KIT = ROOT / "art" / "alpha"
VECTORS = ROOT / "contracts" / "signature-vectors.v1.json"
MIN_FREE = 10_240  # bytes that must be left of 65,536
SCRIPTS = ["sg.net", "sg.life", "sg.look", "sg.menu", "sg.item", "sg.home", "sg.catch", "sg.post", "sg.claw", "sg.shop", "sg.stick"]
ARTKIT = Path(__file__).with_name("sg.artkit.lsl")  # a setup helper
MONEY = r"\bmoney\s*\(|llSetPayPrice|llGiveMoney|llTransferLindenDollars|PERMISSION_DEBIT|\btransaction_result\b"
OPERATOR_CODES = {"ALREADY_RELEASED", "NOT_QUARANTINED", "RELEASE_NOT_ALLOWED"}  # no object gets these
SPOT_CODES = {"CATCH_LIMIT", "NO_COINS", "SPOT_INACTIVE"}  # sg.catch, sg.claw and sg.post

problems: list[str] = []


def problem(text: str) -> None:
    problems.append(text)
    print("  PROBLEM", text)


# ---- Language server

def server_path() -> Path:
    found = sorted((Path.home() / ".vscode" / "extensions").glob("sekkmer.vscode-lsl-lsp-*/server/out/index.js"),
                   key=lambda p: [int(n) for n in re.findall(r"\d+", p.parts[-4].rsplit("-", 1)[1])])
    if not found:
        sys.exit("The VS Code extension sekkmer.vscode-lsl-lsp is not installed, so nothing was checked.")
    return found[-1]


def analyse(files: list[Path]) -> dict[Path, tuple[list[dict], int | None]]:
    """Diagnostics and estimated free Mono memory for each file. One server per file, because one server can block on its pipes."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(zip(files, pool.map(analyse_one, files)))


def analyse_one(file: Path) -> tuple[list[dict], int | None]:
    files = [file]
    proc = subprocess.Popen(["node", str(server_path()), "--stdio"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    watchdog = threading.Timer(50, proc.kill)  # a hung server must not hang the check
    watchdog.daemon = True
    watchdog.start()

    def send(**message) -> None:
        data = json.dumps({"jsonrpc": "2.0", **message}).encode()
        proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
        proc.stdin.flush()

    def receive() -> dict:
        size = 0
        while (line := proc.stdout.readline()) not in (b"\r\n", b""):
            if line.lower().startswith(b"content-length"):
                size = int(line.split(b":")[1])
        if not size:
            sys.exit("The language server stopped without an answer.")
        return json.loads(proc.stdout.read(size))

    uris = {f.resolve().as_uri().lower(): f for f in files}
    ids = {}
    notes: dict[Path, list[dict]] = {}
    free: dict[Path, int | None] = {}
    send(id=1, method="initialize", params={"processId": None, "rootUri": None, "capabilities": {"textDocument": {"inlayHint": {}}},
         "initializationOptions": {"measure": {"inlayHints": True}, "definitions": {"autoUpdate": False}}})
    while len(notes) < len(files) or len(free) < len(files):
        message = receive()
        if "method" in message and "id" in message:
            count = len(message["params"]["items"]) if message["method"] == "workspace/configuration" else 0
            send(id=message["id"], result=[None] * count if count else None)
        elif message.get("id") == 1:
            send(method="initialized", params={})
            for n, f in enumerate(files, 100):
                ids[n] = f
                uri = f.resolve().as_uri()
                send(method="textDocument/didOpen", params={"textDocument": {"uri": uri, "languageId": "lsl", "version": 1, "text": f.read_text("utf-8")}})
                send(id=n, method="textDocument/inlayHint", params={"textDocument": {"uri": uri},
                     "range": {"start": {"line": 0, "character": 0}, "end": {"line": 99999, "character": 0}}})
        elif message.get("id") in ids:
            text = json.dumps(message.get("result"))
            match = re.search(r"Mono free est\. ([\d,]+) B", text)
            free[ids[message["id"]]] = int(match[1].replace(",", "")) if match else None
        elif message.get("method") == "textDocument/publishDiagnostics":
            uri = message["params"]["uri"].replace("%3A", ":").lower()
            if uri in uris:
                notes[uris[uri]] = message["params"]["diagnostics"]
    watchdog.cancel()
    proc.kill()
    return notes[file], free[file]


def blank(source: str, strings: bool) -> str:
    """Source without comments, and without the text inside strings if asked. Line numbers stay."""
    def replace(match: re.Match) -> str:
        if match[0][0] == '"':
            return '""' + "\n" * match[0].count("\n") if strings else match[0]
        return "\n" * match[0].count("\n")
    return re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', replace, source, flags=re.S)


def language(files: list[Path]) -> None:
    print("Language and memory")
    for f, (notes, free) in analyse(files).items():
        source = f.read_text("utf-8")
        for note in notes:
            line = source.split("\n")[note["range"]["start"]["line"]]
            if "Condition is always" in note["message"] and re.search(r"\b(SERVER|POP|CROAK)\b", line):
                continue  # a setting that is still a placeholder
            if note.get("severity", 1) <= 2:
                problem(f"{f.name}:{note['range']['start']['line'] + 1} {note['message']}")
        code = blank(source, True)
        for left, right in ("{}", "()", "[]"):
            if code.count(left) != code.count(right):
                problem(f"{f.name}: {code.count(left)} {left} but {code.count(right)} {right}")
        defined = {m[1]: m.start() for m in re.finditer(r"^(?:(?:integer|float|string|key|vector|rotation|list) )?(\w+)\([^;{]*\)\s*\{", code, re.M)}
        for name, at in defined.items():
            first = min(m.start() for m in re.finditer(rf"\b{name}\s*\(", code))
            if first < at and not re.match(rf"(?:\w+ )?{name}", code[at:] if first >= at else ""):
                problem(f"{f.name}: {name}() is used before it is defined (house rule)")
        if "\t" in source:
            problem(f"{f.name}: tabs")
        if found := re.search(MONEY, code):
            problem(f"{f.name}: {found[0]} has to do with money. Everything is free (D-029)")
        if free is None:
            problem(f"{f.name}: no memory estimate")
        elif free < MIN_FREE:
            problem(f"{f.name}: only {free:,} bytes free by estimate")
        shown = f"{free:,}" if free is not None else "?"
        print(f"  {f.name:<18} {source.count(chr(10)):>4} lines, estimated free memory {shown} of 65,536 bytes")


# ---- Mesh kit

def lsl_list(source: str, name: str) -> list:
    """Entries of a constant list: vectors as number lists, everything else as text."""
    match = re.search(rf"list {name} = \[(.*?)\];", source, re.S)
    if not match:
        problem(f"list {name} is missing")
        return []
    return [vector(e) if e[0] == "<" else e for e in re.findall(r'<[^>]*>|"[^"]*"|[\w.-]+', match[1])]


def vector(text: str) -> list[float]:
    return [float(n) for n in re.findall(r"-?[\d.]+", text)]


def constant(source: str, name: str) -> str:
    match = re.search(rf"\b{name} = ([^;]+);", source)
    return match[1] if match else ""


def load_kit() -> tuple[dict, dict, set[str]]:
    """look_table.json and layout.json, brought to the links of game-rules-v2.md, and what the kit does not have yet."""
    look, layout = (json.loads((KIT / f).read_text("utf-8")) for f in ("look_table.json", "layout.json"))
    faces, waiting = look["faces"], set()
    if "sg_feet" in faces:
        waiting.add("feet on sg_body")
        faces["sg_body"] += faces.pop("sg_feet")
    if "sg_wear" not in faces:
        waiting.add("sg_wear")
        faces["sg_wear"] = [{"texture": "wear", "tint": [1.0, 1.0, 1.0], "alpha_mode": "none"}] * 6
    if len(faces["sg_leaf"]) < 2:
        waiting.add("speech bubble on sg_leaf")
        faces["sg_leaf"].append({"texture": "speech", "tint": [1.0, 1.0, 1.0], "alpha_mode": "none", "fullbright": True})
    return look, layout, waiting


def same(what: str, script, kit) -> None:
    if script != kit:
        problem(f"{what}: the script has {script}, the mesh kit {kit}")


def kit(code: dict[str, str], spec: str) -> None:
    print("Mesh kit")
    table_, layout, waiting = load_kit()
    look, life = code["sg.look"], code["sg.life"]
    for what in sorted(waiting):
        print(f"  WAITING the mesh kit does not have {what} yet. The script follows game-rules-v2.md")

    def name(texture: str | None) -> str:
        return "TEXTURE_BLANK" if texture in (None, "blank") else "T_" + texture.upper()

    # Alleles
    for config, gene, key in (("SKIN", "BC", "skin_tint"), ("MARK", "BC", "pattern_tint"), ("INK", "BC", "outline_tint"), ("BELLY", "BL", "tint"), ("SHINE", "GL", "tint")):
        same(f"sg.look {config}", lsl_list(look, config), [a[key] for a in table_[gene].values()])
    for config, gene, key in (("PATTERNS", "PT", "texture"), ("EYES", "EC", "texture"), ("GLITTERS", "GL", "body_glitter"), ("SPARKLES", "GL", "tail_sparkle")):
        same(f"sg.look {config}", lsl_list(look, config), [name(a[key]) for a in table_[gene].values()])
    settings, files = set(re.findall(r"^string (T_\w+) =", look, re.M)), {name(f.stem) for f in (KIT / "textures").glob("*.png")}
    for t in sorted(settings - files):
        if t in ("T_WEAR", "T_SPEECH") and waiting:
            print(f"  WAITING the mesh kit has no {t[2:].lower()}.png yet")
        else:
            problem(f"sg.look {t} has no picture in the mesh kit")
    for t in sorted(files - settings):
        problem(f"sg.look has no setting for {t}")

    # Allele number to face or cell, as the script computes it
    for n, a in enumerate(table_["ES"].values()):
        same(f"faces of ES{n + 1:02}", (n, n + 3), (a["eye_face"], a["lid_face"]))
    same("faces of TL", list(range(6)), [a["face"] for a in table_["TL"].values()])
    first = 0 if "feet on sg_body" in waiting else 5
    same("faces of FT", [first, first + 1, first + 2], [a["face"] for a in table_["FT"].values()])
    same("eye columns", [n % 4 for n in range(8)], [a["column"] for a in table_["EC"].values()])
    same("eye rows", list(range(4)), [a["row"] for a in table_["PU"].values()])
    same("eye repeats", [0.25, 0.25], table_["eye_cells"]["repeats"])
    for cell, offset in table_["eye_cells"]["offset_by_EC_PU"].items():
        column, row = (int(cell[2:4]) - 1) % 4, int(cell[7:9]) - 1
        same(f"eye cell {cell}", [(column + 0.5) / 4 - 0.5, 0.5 - (row + 0.5) / 4], offset)

    # Animations
    lid, tail = table_["eyelids"], table_["tail_sparkle_anim"]
    for constant_name, frame in lid["still_frames"].items():
        if constant(look, constant_name.upper()):
            same(f"eyelid frame {constant_name}", constant(look, constant_name.upper()), str(frame))
    loop = lid["blink_loop"]
    for wanted in (f"side, {lid['columns']}, {lid['rows']}, {loop['start']:.1f}, {loop['length']:.1f}, {loop['fps']:.1f})", "integer side = 3 + gene(\"ES\")",
                   f"frame % {lid['columns']}, frame / {lid['columns']}, {lid['columns']}, {lid['rows']})",
                   f"3, {tail['columns']}, {tail['rows']}, 0.0, {tail['columns'] * tail['rows']:.1f}, {tail['fps']:.1f})"):
        if wanted not in look:
            problem(f"sg.look does not contain {wanted}, which the mesh kit asks for")

    # Every face call in showLook() must be the one the kit describes, and there may be no other
    tints = {"BC skin_tint": "skin", "BC outline_tint": "ink", "BC pattern_tint": "mark", "BL tint": "belly", "GL tint": "shine", "[1.0, 1.0, 1.0]": "WHITE"}
    textures = {"PT texture": "pattern", "GL body_glitter": "glitter", "GL tail_sparkle": "sparkle"}
    modes = {"none": "NONE", "blend": "BLEND", "mask 128": "MASK"}
    expected = []
    for link, faces in table_["faces"].items():
        for n, f in enumerate(faces):
            side = {"FT": '5 + gene("FT")', "TL": 'gene("TL")'}.get(f.get("shown_when"), str(n))
            if link == "sg_wear":
                side = "worn"
            if link != "sg_eyes":
                expected.append(f"face({'me' if link == 'sg_body' else 'link'}, {side}, {textures.get(f['texture']) or name(f['texture'])}, {tints.get(str(f['tint']), f['tint'])}, PRIM_ALPHA_MODE_{modes[f['alpha_mode']]})")
            if f.get("fullbright") and f"PRIM_FULLBRIGHT, {n}, TRUE" not in look:
                problem(f"{link} face {n} is not full bright")
    show = look[look.index("\nlist bubble("):look.index("\nvoice()")]
    used = re.findall(r"(?:\+=|return) (face\(.*?PRIM_ALPHA_MODE_\w+\))", show)
    for call in sorted(set(expected) - set(used)):
        problem(f"sg.look lacks {call}")
    for call in sorted(set(used) - set(expected)):
        problem(f"sg.look has {call}, which is not in the mesh kit")

    # Layout
    parts, places, sizes = lsl_list(life, "PARTS"), lsl_list(life, "PLACE"), lsl_list(life, "SIZE")
    same("sg.life BODY", vector(constant(life, "BODY")), layout["links"]["sg_body"]["size"])
    same("sg.life GROUND", float(constant(life, "GROUND")), layout["ground_below_root"])
    for part, place, size in zip([p.strip('"') for p in parts], places, sizes, strict=True):
        there = layout["links"].get(part)
        if not there:
            print(f"  WAITING layout.json has no {part}, so its place and size are a guess")
            continue
        same(f"place of {part}", place, there["offset"])
        same(f"size of {part}", size, there["size"])
    if "talk" in layout:
        talk = layout["talk"]
        same("sg.life TALK_TURN", vector(constant(life, "TALK_TURN")), talk["rotation"])
        same("sg.life TALK_PLACE", vector(constant(life, "TALK_PLACE")), talk["offset"])
        same("sg.life TALK_HAT", float(constant(life, "TALK_HAT")), round(talk["offset_with_hat"][2] - talk["offset"][2], 5))
        same("sg.life TALK_RISE", float(constant(life, "TALK_RISE")), talk["rise"])
        same("size of sg_leaf while he talks", sizes[6], talk["size"])
    else:
        print("  WAITING layout.json has no talk, so the place of the speech bubble is a guess")
    if "WEAR" in table_:
        same("faces of the clothes", [c.strip('"') for c in lsl_list(look, "CLOTHES")], sorted(table_["WEAR"], key=lambda c: table_["WEAR"][c]["face"]))
    if "baby_sg_young" in layout:
        same("place of sg_young at baby", places[5], layout["baby_sg_young"]["offset"])
        same("sg.life BABY_SIZE", vector(constant(life, "BABY_SIZE")), layout["baby_sg_young"]["size"])
    else:
        print("  WAITING layout.json has no baby_sg_young, so the baby tail is not compared")

    # The home and the frog spot
    home = json.loads((KIT / "home" / "layout.json").read_text("utf-8"))["objects"]["mushroom_home"]
    flat = lambda rows: [n for row in rows for n in (row["floor"], row["yaw"])]
    for name_, rows in (("INSIDE", home["places"]), ("OUTSIDE", [home["front"], home["front_window"]])):
        same(f"sg.home {name_}", [n if isinstance(n, list) else float(n) for n in lsl_list(code["sg.home"], name_)], flat(rows))
    doors = [float(d) for d in lsl_list(code["sg.home"], "DOOR")]
    same("sg.home DOOR, first and last", [doors[0], doors[-1]], [home["door"]["nearly_shut"], home["door"]["wide_open"]])
    things = json.loads((KIT / "things" / "layout.json").read_text("utf-8"))["objects"]
    same("sg.catch SPREAD", float(constant(code["sg.catch"], "SPREAD")), things["frog_spot"]["eyes_spread"])
    for link in ("sg_spot_worm", "sg_spot_coin"):
        if link not in things["frog_spot"]["links"]:
            print(f"  WAITING the frog spot in the kit has no {link} yet")
    claw = json.loads((KIT / "claw" / "layout.json").read_text("utf-8"))["objects"]["claw_machine"]
    for constant_name, wanted in (("RAIL_A", claw["claw"]["rail_left"]), ("RAIL_B", claw["claw"]["rail_right"]), ("DOWN", [claw["claw"]["drop"]]), ("GIFTS_AT", claw["claw"]["gifts_at"]),
                                  ("CARRIED", claw["prize"]["under_the_claw"]), ("TRAY", claw["links"]["sg_prize"]["offset"])):
        same(f"sg.claw {constant_name}", vector(constant(code["sg.claw"], constant_name)), wanted)
    prizes = [p.strip('"').split("_")[0] for p in lsl_list(code["sg.claw"], "PRIZES")[::2]]
    same("faces of sg_prize", ["bug", *prizes[4:]], claw["links"]["sg_prize"]["faces"])
    stick = json.loads((KIT / "stick" / "layout.json").read_text("utf-8"))["objects"]["worm_stick"]
    for script, links in (("sg.claw", claw["links"]), ("sg.stick", stick["links"])):
        for link in re.findall(r'llGetLinkName\(i\) == "(\w+)"', code[script]):
            if link not in links:
                problem(f"{script} looks for {link}, which the kit does not have")
    helper = blank(ARTKIT.read_text("utf-8"), False)
    same("FROG in sg.artkit", ["T_" + t.strip('"').upper() for t in lsl_list(helper, "FROG")], re.findall(r"^string (T_\w+) =", look, re.M))
    same("STICK in sg.artkit", ["T_" + t.strip('"').upper() for t in lsl_list(helper, "STICK")], re.findall(r"^string (T_\w+) =", code["sg.stick"], re.M))

    # Growth, from the spec's stage table
    rows = re.findall(r"^\| `\w+` \| [\d ].*?\| (.*?) \|$", spec[spec.index("## Life stages"):spec.index("## Care")], re.M)
    grown = [int(re.search(r"(\d+)%", r)[1]) / 100 for r in rows]
    if [float(s) for s in lsl_list(life, "SIZES")] != grown:
        problem(f"SIZES in sg.life differ from the spec: {grown}")
    if float(constant(life, "GIRL")) != int(re.search(r"girls (\d+)%", rows[-1])[1]) / 100:
        problem("GIRL in sg.life differs from the spec")
    if "growth" in layout:
        same("growth", grown + [float(constant(life, "GIRL"))], list(layout["growth"].values()))
    print(f"  {len(expected)} faces, {len(table_['eye_cells']['offset_by_EC_PU'])} eye cells, tints, textures, frames and layout compared")


# ---- Contract

def table(text: str) -> dict[str, tuple[set[str], set[str]]]:
    """Route -> sent and received names, from the tables in PROTOCOL.md."""
    routes = {}
    for route, sent, received in re.findall(r"^\| `(/v1/[\w/-]+)` \| (.*?) \| (.*?) \|$", text, re.M):
        routes[route] = (set(re.findall(r"`(\w+)`", sent)), set(re.findall(r"`(\w+)`", received)))
    return routes


def contract() -> None:
    print("Contract")
    code = {name: blank((ALPHA / f"{name}.lsl").read_text("utf-8"), False) for name in SCRIPTS}
    spec, rules, protocol = (f.read_text("utf-8") for f in (SPEC, RULES, PROTOCOL))
    net, look, menu = code["sg.net"], code["sg.look"], code["sg.menu"]

    # Verbs
    channel = re.search(r"SG_CH = (-\d+)", spec)[1]
    wanted = set(re.findall(r"`SG1\|([A-Z]+\??)", README.read_text("utf-8")))
    sent, heard = {}, {}
    for name, text in code.items():
        if "SG_CH" in text and f"SG_CH = {channel};" not in text:
            problem(f"{name}: SG_CH is not {channel}")
        for line in text.split("\n"):
            verbs = re.findall(r'"SG1\|([A-Z]+\??)', line)
            if name in ("sg.item", "sg.catch", "sg.post") and "SG1|BLANK" in line:
                verbs = ["BLANK"]
            into = sent if re.search(r"ll(Region)?Say(To)?\(", line) else heard
            for verb in verbs:
                into.setdefault(verb, set()).add(name)
            if name in ("sg.net", "sg.home", "sg.life"):
                for verb in re.findall(r'(?:verb|words, 1\)) == "([A-Z]+\??)"', line):
                    if verb in wanted:
                        heard.setdefault(verb, set()).add(name)
    for verb in sorted(wanted | set(sent) | set(heard)):
        if verb not in wanted:
            problem(f"verb {verb} is not in the README")
        if verb not in sent or verb not in heard:
            problem(f"verb {verb}: sent by {sent.get(verb)}, heard by {heard.get(verb)}")
        print(f"  {verb:<9} {', '.join(sorted(sent.get(verb, [])))} -> {', '.join(sorted(heard.get(verb, [])))}")

    # Link messages inside the frog
    known = {name: set(re.findall(r'verb == "([A-Z]+)"', code[name])) for name in ("sg.net", "sg.life", "sg.look", "sg.menu")}
    calls = [("sg.look", r'TO_FROG, "([A-Z]+)', ("sg.life", "sg.look", "sg.menu")), ("sg.life", r'TO_FROG, "([A-Z]+)', ("sg.look", "sg.menu")), ("sg.life", r'TO_NET, "([A-Z]+)', ("sg.net",)), ("sg.net", r'\btell\("([A-Z]+)', ("sg.life", "sg.look", "sg.menu")), ("sg.menu", r'\bfrog\("([A-Z]+)', ("sg.life", "sg.look", "sg.menu")),
             ("sg.menu", r'\bnet\("([A-Z]+)', ("sg.net",))]
    for name, call, receivers in calls:
        for verb in sorted(set(re.findall(call, code[name]))):
            heard_by = [other for other in receivers if verb in known[other]]
            print(f"  link message {verb:<9} {name} -> {', '.join(heard_by)}")
            if not heard_by:
                problem(f"link message {verb} from {name} has no receiver")

    # Requests. Values that hold a variable end in a quote, "" and "|" are written out
    routes = table(protocol)
    every = {}
    for script, common in (("sg.net", {"animal_id", "epoch", "region", "sent_at"}), ("sg.catch", {"spot_id", "region", "sent_at"}), ("sg.post", {"spot_id", "region", "sent_at"}), ("sg.claw", {"spot_id", "region", "sent_at"}), ("sg.shop", {"spot_id", "region", "sent_at"})):
        text, used = code[script], every.setdefault(script, {})
        for statement in re.findall(r"\badd(?:First)?\(\"/v1/.*?;", text, re.S):
            path = re.match(r'add(?:First)?\("([^"]+)"', statement)[1]
            used.setdefault(path, set()).update(re.findall(r'(?:"|\|)([a-z_]+)\|"', statement))
        if script == "sg.post":
            used["/v1/post/next"] = set(re.findall(r'"(sent)\|"', text))
        signed = set(re.findall(r'"(animal_id|spot_id|epoch|region|sent_at)", ', text[text.index("\nsend()"):text.index("\npump()")]))
        if signed != common:
            problem(f"{script}: signed fields are {signed}")
        for path, names in sorted(used.items()):
            if path not in routes:
                problem(f"{script} uses {path}, which is not in the protocol")
                continue
            expected = routes[path][0] - {"region", "true", "false", "frog", "bug", "coin", "animal_id"}
            if names != expected:
                problem(f"{script} {path} sends {sorted(names)}, the protocol wants {sorted(expected)}")
            print(f"  {path:<16} {script:<9} sends {', '.join(sorted(names)) or 'only the signed fields'}")
    missing = {r for r in routes if "/admin/" not in r} - {p for used in every.values() for p in used}
    if missing:
        problem(f"no script uses {sorted(missing)}")

    # Replies
    section = protocol[protocol.index("### State"):protocol.index("### Claiming")]
    state = {n for row in re.findall(r"^\| (`.*?) \|", section, re.M) for n in re.findall(r"`(\w+)`", row)}
    reply = set().union(state, *(names[1] for names in routes.values()), {"ok", "code", "field", "reasons", "animal_ids", "server_time", "retry_in_s", "resets_at", "price"})
    read = set(re.findall(r'field\(body, "(\w+)"\)', net))
    names = re.search(r"list names = \[(.*?)\];", net, re.S)[1] + "".join(re.findall(r"patch\(body, \[(.*?)\]", net))
    read |= set(re.findall(r'"(\w+)"', names))
    for script in ("sg.catch", "sg.post", "sg.claw", "sg.shop"):
        read |= set(re.findall(r'field\((?:body|gQuota|one), "(\w+)"\)', code[script]))
    for name in sorted(read - reply):
        problem(f"a script reads {name}, which no reply has")
    print(f"  {len(read)} reply fields are read, all in the protocol" if read <= reply else "")

    # Refusals
    codes = set(re.findall(r"^\| `([A-Z_]+)` \| \d{3} \|", protocol, re.M))
    refusal = menu[menu.index("\nrefused("):menu.index("\nchoosePartner(")]
    reasons, answers = re.findall(r"say = \[(.*?)\];", refusal, re.S)
    handled = set(re.findall(r'code == "([A-Z_]+)"', net + refusal)) | set(re.findall(r'"([A-Z_]+)", "', answers))
    for code_name in sorted(SPOT_CODES - set(re.findall(r'code == "([A-Z_]+)"', code["sg.catch"] + code["sg.claw"] + code["sg.post"]))):
        problem(f"refusal {code_name} is not handled at the frog spot")
    for code_name in sorted(codes - handled - OPERATOR_CODES - SPOT_CODES):
        problem(f"refusal {code_name} is not handled")
    for code_name in sorted(handled - codes):
        problem(f"refusal {code_name} is not in the protocol")
    order = re.findall(r"`([A-Z_]+)`", re.search(r"`reasons` is always in this order: (.*)", protocol)[1])
    if order != re.findall(r'"([A-Z_]+)", "', reasons):
        problem("the reasons differ from the protocol")
    print(f"  {len(handled)} refusal codes handled, {len(OPERATOR_CODES | SPOT_CODES)} do not concern a frog")

    # Stages, genes, versions, links
    stages = re.findall(r"^\| `(\w+)` \| \d", spec[spec.index("## Life stages"):spec.index("## Care")], re.M)
    for name in ("sg.life", "sg.look"):
        if stages != re.findall(r'"(\w+)"', re.search(r"list STAGES = \[(.*?)\]", code[name])[1]):
            problem(f"stages in {name} differ from the spec: {stages}")
    server_stages = re.search(r"\| `stage` \| (.*?) \|", protocol)[1]
    if re.findall(r"`(\w+)`", server_stages) != stages:
        problem(f"the server's PROTOCOL.md still lists other stages: {server_stages}")
    registry = json.loads((ROOT / "contracts/genetics/alleles.v2-alpha.json").read_text("utf-8"))
    if [g["id"] for g in registry["loci"]] != re.findall(r'"(\w+)"', re.search(r"list GENES = \[(.*?)\]", look)[1]):
        problem("genes in sg.look differ from the registry")
    sizes = {g["id"]: len(g["alleles"]) for g in registry["loci"]}
    if len(lsl_list(look, "VOICES")) != sizes["VO"]:
        problem("sg.look VOICES does not have one sound per allele of VO")
    if f'RULES = "{registry["registryVersion"]}"' not in net:
        problem("RULES in sg.net is not the registry version")
    if f'MANIFEST = "{re.search(r"manifest `([^`]+)`", protocol)[1]}"' not in net:
        problem("MANIFEST in sg.net is not the protocol's")
    links = set(re.findall(r"`(sg_\w+)`", "".join(re.findall(r"^\| (`sg_.*?) \|", rules, re.M)))) - {"sg_body"}
    for name in ("sg.life", "sg.look"):
        found = re.findall(r'"(sg_\w+)"', re.search(r"list PARTS = \[(.*?)\]", code[name])[1])
        if links != set(found):
            problem(f"link names in {name} differ from the rules: {sorted(links ^ set(found))}")

    # Food and clothes
    gifts = protocol[protocol.index("### Gifts"):protocol.index("### Clothes")]
    codes_of = {kind: re.findall(r"`(\w+)`", row) for kind, row in re.findall(r"^\| `(food|treat|meal|wear)` \| (.*?) \|", gifts, re.M)}
    order = re.findall(r"\d (\w+)", re.search(r"\| `sg_wear` \| (.*?) \|", rules)[1])
    clothes = [c.strip('"') for c in lsl_list(look, "CLOTHES")]
    if clothes != codes_of["wear"] or [c.split("_")[0] for c in clothes] != order:
        problem(f"CLOTHES in sg.look differ: {clothes}")
    if [c.strip('"') for c in lsl_list(menu, "CLOTHES")][::2] != clothes:
        problem("CLOTHES in sg.menu differ from sg.look")
    if [c.strip('"') for c in lsl_list(code["sg.home"], "FOOD")] != codes_of["meal"]:
        problem("FOOD in sg.home differs from the protocol")
    caught = re.findall(r"`(\w+)`", re.search(r"`item_code` of a bug is (.*?)\.", protocol)[1])
    if [c.strip('"') for c in lsl_list(code["sg.catch"], "BUGS")][::2] != caught:
        problem("BUGS in sg.catch differ from the protocol")
    if [c.strip('"') for c in lsl_list(code["sg.claw"], "PRIZES")][::2] != [*codes_of["treat"], "soup", *clothes]:
        problem("PRIZES in sg.claw differ from the protocol")
    odds = re.search(r"written on the machine:\*\* (.*?2%)", rules)[1].replace("strawberry", "a strawberry").replace("one of the four boost hats", "a hat with a boost")
    same("the odds on the claw machine", constant(code["sg.claw"], "ODDS").strip('"'), odds)
    if constant(code["sg.claw"], "PRICE") != re.search(r"One game costs (\d+) coins", protocol)[1]:
        problem("PRICE in sg.claw differs from the protocol")
    price_rows = lambda text: {c: re.sub(r"\D+", " ", row[1]).split() for row in re.findall(r"^\|(?: [^|]+ \|)?? ((?:`\w+`(?:, )?)+) \|(?: `\w+` \|)? *([^|]+?) \|$", text, re.M) for c in re.findall(r"`(\w+)`", row[0]) if c != "item_code"}
    there = price_rows(protocol[protocol.index("### The coin shop"):protocol.index("### The post")])
    ruled = price_rows(rules[rules.index("### Coin shop"):rules.index("### Claw machine")])
    if sorted(c.strip('"') for c in lsl_list(code["sg.shop"], "THINGS")[::4]) != sorted(there) or set(there) != set(ruled):
        problem(f"THINGS in sg.shop differ from the protocol {sorted(there)} or the rules {sorted(ruled)}")
    for thing in sorted(set(there) & set(ruled) - {"home"}):
        if there[thing] != ruled[thing]:
            problem(f"the price of {thing}: protocol {there[thing]}, rules {ruled[thing]}")
    for shared in ("tell", "field", "add", "send", "noted", "hand", "checkContents", "opened"):  # LSL has no include
        texts = {re.search(rf"^(?:\w+ )?{shared}\([^\n]*?(?:\}}|\n\{{.*?\n\}})$", code[n], re.M | re.S)[0] for n in ("sg.claw", "sg.shop")}
        if len(texts) != 1:
            problem(f"{shared}() differs between sg.claw and sg.shop")
    names = {re.search(r'STICK = "([^"]+)"', code[n])[1] for n in ("sg.home", "sg.catch", "sg.shop")}
    if len(names) != 1:
        problem(f"the worm stick has several names: {names}")
    print(f"  {len(clothes)} clothes, {len(codes_of['food'])} foods and {len(caught)} caught bugs, as in the protocol")
    for name, text in code.items():
        if "berr" in text.lower().replace("strawberry", ""):
            problem(f"{name}: berries")
        for found in re.findall(r"\b[0-9a-f]{64}\b", text):
            if found != "00112233445566778899aabbccddeeff" * 2:
                problem(f"{name}: a key in the source")

    kit(code, spec)
    print("Contract, continued")

    # Signatures: the texts in the script, the vectors, and the message layout
    vectors = json.loads(VECTORS.read_text("utf-8"))["vectors"]
    life = code["sg.life"]
    test = life[life.index("selfTest()"):life.index("\ndefault\n")]
    for v in vectors:
        message = "\n".join(["SPRIGLET1", v["path"], v["objectKey"], v["ownerId"], v["body"]])
        made = base64.b64encode(hmac.new(v["key"].encode(), message.encode(), hashlib.sha256).digest()).decode()
        parts = [f'"{v["key"]}"', f'"{v["signature"]}"', f'"{json.loads(v["body"])["region"]}"', "SPRIGLET1\\n" + "\\n".join([v["path"], v["objectKey"], v["ownerId"]]) + '\\n" + body']
        if made != v["signature"] or any(part not in test for part in parts):
            problem("a signature vector does not match the self-test in sg.life")
    if '"SPRIGLET1\\n" + path + "\\n" + object + "\\n" + owner + "\\n" + body, "sha256"' not in net:
        problem("sg.net builds the signed message differently")
    for name in ("sg.catch", "sg.post", "sg.claw", "sg.shop"):
        if '"SPRIGLET1\\n" + path + "\\n" + (string)llGetKey() + "\\n" + (string)llGetOwner() + "\\n" + body, "sha256"' not in code[name]:
            problem(f"{name} builds the signed message differently")
    print("  Both signature vectors are in the self-test and correct")

    # What he says: the lines of the plan with bugs for berries, and new ones
    lines = re.findall(r'"((?:[^"\\]|\\.)*)"', re.search(r"list LINES = \[(.*?)\];", menu, re.S)[1])
    rows = [lines[i:i + 5] for i in range(0, len(lines), 5)]
    if len(lines) % 5 or len(rows) < 20:
        problem(f"sg.menu has {len(lines)} texts, not five for each of at least 20 lines")
    plan = (SPEC.parent / "family-trust-plan.md").read_text("utf-8").replace("Berries", "Bugs").replace("berry", "bug").replace("The mushroom said", "The leaf said")
    known_lines = sum(f"| {row[1]} | {row[2]} / {row[3]} | {row[4]} |" in plan for row in rows)
    if known_lines < 20:
        problem(f"only {known_lines} of the 20 old bubble lines are left")
    for row in rows:
        if any(len(b.encode()) > 24 for b in row[2:4]):
            problem(f"answer longer than 24 bytes: {row[2:4]}")
    print(f"  {len(rows)} bubble lines, {known_lines} of them from the plan")

    for name, text in code.items():
        if re.search(r"https?://(?!example\.invalid)", text):
            problem(f"{name}: a real server address")
    for name in ("sg.net", "sg.catch", "sg.post", "sg.claw", "sg.shop"):
        if code[name].count("https://") != 1:
            problem(f"{name} does not have exactly one server address")


BAD = """integer gA = 1;
early() { late(); }
money(integer paid) { llGiveMoney(llGetOwner(), paid); llSetPayPrice(1, [1]); llTransferLindenDollars(llGetOwner(), 1); }
late() { state other; integer x = "a"; llSay(0); llNope(); gB = 2; }
default { state_entry() { early(); return 1; } touch_strat(integer n) { gA = 2; } }
state other { state_entry() { integer y = TRUE ? 1 : 2; } }
"""


def self_test() -> None:
    with tempfile.TemporaryDirectory() as folder:
        f = Path(folder) / "bad.lsl"
        f.write_text(BAD, "utf-8")
        language([f])
    text = "\n".join(problems)
    missed = [w for w in ("llNope", "gB", "llSay expects", "Cannot assign string", "State change", "late() is used", "touch_strat", "'?'") if w not in text]
    missed += [w for w in ("money(integer paid) {}", "llSetPayPrice(1, [])", "llGiveMoney(who, 1)", "llTransferLindenDollars(who, 1)") if not re.search(MONEY, w)]
    if "bad.lsl: money( has to do with money" not in text:
        missed.append("money")
    if missed:
        sys.exit(f"\nThe checker missed: {missed}")
    # One mistake at a time against the mesh kit
    code = {name: blank((ALPHA / f"{name}.lsl").read_text("utf-8"), False) for name in ("sg.look", "sg.life", "sg.home", "sg.catch", "sg.claw", "sg.stick")}
    spec = SPEC.read_text("utf-8")
    for script, right, wrong in (
            ("sg.look", "<0.7527, 0.6998", "<0.7528, 0.6998"), ("sg.look", "[T_PATTERN_SPOTS, T_PATTERN_CLEAR", "[T_PATTERN_CLEAR, T_PATTERN_SPOTS"),
            ("sg.look", "face(me, 4, glitter", "face(me, 3, glitter"), ("sg.look", "face(link, 0, T_TAILS", "face(link, 3, T_TAILS"),
            ("sg.look", "SLEEPY = 26", "SLEEPY = 27"), ("sg.look", "0.0, 24.0, 8.0", "0.0, 32.0, 8.0"), ("sg.look", "3 + gene", "2 + gene"),
            ("sg.look", "PRIM_FULLBRIGHT, 3", "PRIM_FULLBRIGHT, 2"), ("sg.life", "0.78", "0.70"), ("sg.life", "GIRL = 0.94", "GIRL = 0.95"),
            ("sg.life", "0.07623", "0.07624"), ("sg.life", "GROUND = 0.17095", "GROUND = 0.18"), ("sg.home", "0.24399", "0.25399"), ("sg.catch", "SPREAD = 0.12", "SPREAD = 0.2"),
            ("sg.claw", "DOWN = 0.33", "DOWN = 0.45"), ("sg.stick", '"sg_tip"', '"sg_top"')):
        problems.clear()
        kit({**code, script: code[script].replace(right, wrong, 1)}, spec)
        if right not in code[script] or not problems:
            sys.exit(f"\nThe checker missed {wrong} in {script}")
    problems.clear()
    kit(code, spec)
    if problems:
        sys.exit("\nThe mesh kit check complains about the real scripts, so the self-test proves nothing about it.")
    print("\nThe checker found every planted mistake.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        sys.exit()
    if sys.argv[1:]:
        language([Path(a) for a in sys.argv[1:]])
    else:
        language([*(ALPHA / f"{name}.lsl" for name in SCRIPTS), ARTKIT])
        contract()
    print(f"\n{len(problems)} problem(s)")
    sys.exit(bool(problems))
