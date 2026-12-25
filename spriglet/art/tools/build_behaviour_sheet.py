"""Behaviour spreadsheet. Rules from docs/spriglet/game-rules-v2.md, lines from the scripts, film times from the film.

    python spriglet/art/tools/build_behaviour_sheet.py docs/spriglet/spriglet-behaviour.xlsx
"""
import re
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

ROOT = Path(__file__).parents[2]
OUT = sys.argv[1]
sys.argv = ["cut", ".", "."]
sys.path.insert(0, str(Path(__file__).parent))
sys.dont_write_bytecode = True
from preview_behaviour_cut import FILM  # noqa: E402

at, clock = {}, 0.0
for name, seconds, *_ in FILM:
    at[name] = f"{int(clock // 60)}:{int(clock % 60):02d}"
    clock += seconds
READY, TEAM, LATER = "Works on the PC", "Team builds it", "Later"
home = (ROOT / "lsl/alpha/sg.menu.lsl").read_text("utf-8")
lines = re.findall(r'"((?:[^"\\]|\\.)*)"', home[home.index("list LINES = ["):home.index("];", home.index("list LINES = ["))])
lines = [lines[i:i + 5] for i in range(0, len(lines), 5)]

SHEETS = {
    "Start here": (["Question", "Answer"], [40, 96], [
        ["How does it start?", "Get your free home, like an aquarium. A worm stick comes with it. Then go and catch your frogs"],
        ["How do I catch them?", "Throw the worm into the grass. When something pulls on the cord, tap. The first two are grown-ups, a boy and a girl"],
        ["How do I get him?", "He is in your inventory at once. Put him down near your home and he goes inside. No codes, no typing"],
        ["How many can I catch?", "2 frogs a week, the same for everyone. After those two you still catch coins and bugs"],
        ["What are the coins for?", "The Coin shop (more homes, food, clothes) and the claw machine. Nobody can buy or sell coins"],
        ["What comes after the first two?", "Babies in a bubble. The bubble pops after 2 days"],
        ["How many frogs live in one home?", "2 grown-ups. Little ones stay with their parents until they are grown up. For more frogs you need another home"],
        ["How long until he can have babies?", "When he is grown up and your friend. The first two: day 4. A bubble: 7 days"],
        ["Can a frog I caught have babies?", "Yes. Also when he moves to a new owner and becomes a friend there"],
        ["How long between babies?", "7 days"],
        ["How many babies?", "3 in a lifetime. Frogs you catch later: 1"],
        ["Do they die?", "Never"],
        ["What if I forget to feed him?", "Hungry after 2 days, sick after 5 days. Soup makes him well at once, food from the bowl in two days"],
        ["What if I am away for weeks?", "Take him into your inventory. Time stops for his tummy there"],
        ["How long until he trusts me?", "Friend on day 4, best friend on day 9, family on day 17, with three gifts a day"],
        ["Does he need trust to have babies?", "Yes. He comes out of the home when he is your friend. Then he is tame"],
        ["Do I have to pay?", "No, never. Everything is free. You find coins in the grass and use them for food, clothes and more homes"],
        ["Do I need the home?", "Yes. He lives there, it feeds him, and it shows how everybody is doing"],
        ["What if I have too many?", "Let go: he hops away for good. Or give him to a friend"],
        ["Can coins get rare frogs?", "No. Coins never change looks, luck, number of babies or catches"],
    ]),
    "First week": (["Day", "You do", "What happens"], [12, 50, 70], [
        ["Day 1", "Get your free home and put it down", "The bowl is full. Touch the home and it gives you your worm stick"],
        ["Day 1", "Throw the worm twice", "A grown-up boy and a grown-up girl in your inventory"],
        ["Day 1", "Throw on: 3 bugs and 15 coins", "Play a game on the claw machine. The first game always gives a hat"],
        ["Day 1", "Put both down near the home", "They hide inside. Three gifts each count, then they are Curious and look out"],
        ["Day 4", "Three gifts a day for each", "They are Friends now: they come out and are tame"],
        ["Day 4", "Touch one, choose Breed", "A bubble comes into your inventory. Both parents rest for 7 days"],
        ["Day 6", "Nothing", "Pop! The baby is there"],
        ["Day 8", "Catch two more", "At the latest now a new week has begun: two bubbles from the wild"],
        ["Day 11", "Get a second home", "The first baby is grown up and wants a place. The parents can have the next baby"],
    ]),
    "Catching": (["Rule", "How it works", "Why"], [30, 66, 50], [
        ["What you need", "A worm stick. It comes with the home, one per person. You cannot give it away", "Nobody catches frogs without a home for them"],
        ["Where", "Frog spots: patches of tall grass. Only we can place them", "Nobody can build a fake one"],
        ["The game", "Touch the grass and the worm flies in on its cord. Two eyes peek out and the cord pulls: tap! A miss costs nothing", "Two touches, also with a slow connection. No hook: he just never lets go of a worm"],
        ["What you can pull out", "Frogs, coins and bugs. If you go on, you get everything you have left today, so luck only decides the order", "The same for everyone"],
        ["Frogs", "2 a week, new week every Monday", "Fair for everyone"],
        ["First two", "Grown-ups, one boy and one girl", "You can make babies soon and nobody is stuck without a partner"],
        ["Later ones", "Bubbles with common looks, 1 baby in a lifetime", "Bred frogs stay special"],
        ["Room", "2 grown-up frogs in one home. A frog without a place sleeps until he gets one. A place can be freed 7 days after he moved in", "Like an aquarium. It also stops too many frogs"],
        ["Bugs", "3 a day (guess). Treats that win trust", "There is always something to do"],
        ["Coins", "3 times a day, 5 coins each (guess). You can save them", "Never for sale, never worth L$. Just a game"],
        ["Claw machine", "5 coins for one game. The claw glides, you touch, it drops. Three tries. Miss them all and you still get a bug", "Nobody goes home with nothing"],
        ["In the claw machine (guess)", "Bug 50%, worm soup 15%, strawberry or garden hat 33%, a boost hat 2%. If you have won both simple hats, you get your 5 coins back", "The numbers are written on the machine"],
        ["Account age", "30 days (guess) to catch frogs. Coins and bugs are for everyone", "Stops people from making new accounts for more frogs"],
        ["Giving a frog away", "Allowed. He can still have babies when the new owner has tamed him", "He is a real pet, also there"],
    ]),
    "Food": (["Food", "What it is", "How you get it", "What it does", "Coins (guess)"], [20, 40, 24, 50, 18], [
        ["Fruit flies", "What small froglets eat", "Catch", "A treat: counts as a gift, does not fill him up", ""],
        ["Cricket", "The main food of pet frogs", "Catch, or in a jar", "Caught: a treat. From the jar: fills him up", ""],
        ["Earthworm", "Frogs love them", "Catch, or in a jar", "Caught: a treat. From the jar: fills him up", ""],
        ["Moth", "A treat, his favourite", "Catch", "A treat: counts as a gift. Sparkles", ""],
        ["Jar of crickets", "20 meals", "Coin shop", "Put it at the home. The bowl feeds one frog for about 30 days. Choose Feed in his menu and it also counts as a gift", 20],
        ["Jar of worms", "20 meals", "Coin shop", "The same, other look", 20],
        ["Worm soup", "Warm bowl", "Coin shop, claw machine", "Full and healthy again at once", 10],
        ["Snail", "His friend, the big monster", "Never", "Not food!", ""],
    ]),
    "Clothes": (["Clothes", "How you get it", "Boost, 7 days", "What it changes", "Coins (guess)"], [22, 16, 20, 62, 18], [
        ["Strawberry hat", "Claw machine, Coin shop", "None", "Looks cute. A gift like all clothes", 20],
        ["Garden hat", "Claw machine, Coin shop", "None", "Looks cute", 20],
        ["Ducky hat", "Coin shop", "Big belly", "Stays full 5 days instead of 3. A jar lasts longer", 50],
        ["Little wizard", "Coin shop", "Big heart", "4 gifts a day count instead of 3. Family on day 13 instead of 17, if you keep it going", 50],
        ["Sheriff frog", "Coin shop", "Short rest", "5 days of rest instead of 7, if he or she wears it while breeding", 50],
        ["Propeller cap", "Coin shop", "Jumpy", "Hops and wiggles more. Only fun", 50],
        ["Rules", "", "", "One thing at a time. The boost ends after 7 days, the look stays forever. Clothes move with him to a new owner", ""],
    ]),
    "Growing and trust": (["Step", "When", "What you see"], [26, 40, 80], [
        ["Bubble", "Day 0 to 2, 46% size", "Asleep on his lily leaf"],
        ["Baby", "Day 2 to 5, 60% size", "Eyes open, glitter tail"],
        ["Kid", "Day 5 to 7, 78% size", "His own tail"],
        ["Grown up", "Day 7, 100%, girls 94%", "Can have babies"],
        ["Grandpa, grandma", "After the last baby", "Lives on, talks and wears clothes"],
        ["Shy", "0 gifts", "Stays inside the home, tight eyes"],
        ["Curious", "3 gifts, day 1", "Looks out at you, tight eyes"],
        ["Friend", "10 gifts, day 4", "Comes out, big eyes, hops around. Tame: can have babies"],
        ["Best friend", "25 gifts, day 9", "Tells you secrets"],
        ["Family", "50 gifts, day 17", "Says your name"],
        ["What counts as a gift", "3 a day", "A caught bug, feeding him from his menu, new clothes, or changing his clothes once a day. When the bowl feeds him by itself it does not count"],
    ]),
    "Behaviour": (["What happens", "What he does", "Eyes", "Bubble above him", "Status", "In the video"], [28, 56, 26, 34, 18, 12], [
        ["In the bubble", "The bubble wobbles", "Asleep", "Zzz, now and then", READY, at["jelly"]],
        ["Pop", "Bursts, the baby bounces", "Happy", "First words", READY, at["pop"]],
        ["Shy or curious", "Sits inside the home and looks out", "Tight", "", TEAM, ""],
        ["He becomes a friend", "Comes out of the home", "Happy", "One line", TEAM, ""],
        ["No place in a home", "Sleeps, stays well", "Asleep", "He needs a home", TEAM, ""],
        ["Nothing special", "Tame: every few seconds: breathes, looks around, wiggles or hops. Stays within about 1 m", "Blinks", "", READY, at["daily"]],
        ["Nobody within 20 m", "Stands still, to save power", "Blinks", "", READY, ""],
        ["You move him", "Stays where you put him", "", "", READY, ""],
        ["You touch him", "Opens a short menu", "", "", READY, ""],
        ["You cuddle him", "Bounces, makes his sound", "", "Heart", READY, at["cuddle"]],
        ["A visitor touches him", "Waves", "", "", READY, at["wave"]],
        ["You give him a bug", "Eats it", "Sleepy, 20 seconds", "One line, two answers", READY, at["food"]],
        ["You give him clothes", "Puts them on and bounces", "Happy, 10 seconds", "One line, two answers", TEAM, at["clothes"]],
        ["He eats from the bowl", "Eats", "Sleepy", "", TEAM, ""],
        ["Hungry", "Slower", "Sad", "Small sign", TEAM, at["hungry"]],
        ["Sick", "Does not hop", "Sad", "Small sign", TEAM, at["sick"]],
        ["Breeding", "Both bounce", "Happy", "Heart", READY, at["pair"]],
        ["Let go", "Waves and hops away", "", "Bye", TEAM, ""],
        ["Server offline", "Goes on living, a gift waits", "", "", READY, ""],
    ]),
    "What he says": (["When", "He says", "Answer 1", "Answer 2", "Then he says"], [14, 44, 22, 22, 36],
                     [[{"any": "Any time", "food": "Food", "wear": "Clothes", "soup": "Soup", "best": "Best friend", "wear": "Clothes", "pop": "Bubble pops", "bubble": "In the bubble", "last": "After the last baby"}.get(w, w.capitalize()), *r] for w, *r in lines]),
    "Objects and scripts": (["Object", "Script", "What it does", "Prims (goal)", "Status"], [30, 22, 74, 14, 18], [
        ["Frog", "sg.net", "Talks to the server: who he is, gifts, babies", "5, with a hat 6", TEAM],
        ["", "sg.life", "Moves, hops, grows", "", READY],
        ["", "sg.look", "Colors, eyes, clothes, sounds", "", TEAM],
        ["", "sg.menu", "Menu, words above him, two answers", "", TEAM],
        ["Baby and bubble", "The same four", "It is the same object. He only changes his size and look, so nothing gets swapped or lost", "5", READY],
        ["Home", "sg.home", "2 places for frogs. Hands out the worm stick. Bowl: takes jars and feeds its frogs. Board: shows how everybody is. Door: opens with trust", "10 (guess)", TEAM],
        ["Worm stick", "sg.stick", "You wear it. It draws the cord to the worm in the grass", "Worn: 0", TEAM],
        ["Bugs, clothes, jars", "sg.item", "Finds your nearest frog, or the house, by itself", "1", TEAM],
        ["Frog spot", "sg.catch", "The catching game with the worm. Placed by us", "", TEAM],
        ["Claw machine", "sg.claw", "Takes 5 coins and gives a gift. Placed by us", "", TEAM],
        ["Frog post", "sg.post", "Sends babies into your inventory, wherever you are. One object, placed by us", "", TEAM],
        ["Coin shop", "sg.shop", "Homes, food and clothes for coins. Your first home is free. Placed by us", "", TEAM],
        ["Server", "Cloudflare", "Decides everything that matters, so nobody can cheat", "", TEAM],
    ]),
    "Please decide": (["Question", "My choice for now", "Other way"], [44, 62, 56], [
        ["What does a second home cost?", "300 coins, about a month of daily playing, food included. It keeps the number of frogs healthy", "Cheaper: more frogs. Free: too many frogs"],
        ["Can people give frogs to friends?", "Yes. But then Second Life also lets them sell frogs to each other", "No: nobody can ever sell one, but nobody can give one away either"],
        ["Do tame frogs still need their place in the home?", "Yes, 2 grown-ups for each home. More frogs, more homes", "A tame frog frees his place: one home is enough forever"],
        ["Do caught bugs fill him up?", "No, they are treats. Food costs coins", "Yes: easier, but then nobody needs jars"],
        ["Animesh inside the home?", "No. The same frog inside and outside, about 5 prims", "Yes: about 21 prims for each frog inside"],
        ["Do boosts end?", "After 7 days, the look stays", "Forever: people get it once"],
        ["Prices in coins", "The numbers in Food and Clothes", "You set them, they are easy to change"],
        ["Bubbles", "Always above the frog, never at the house", ""],
    ]),
}
INK, HEAD = "4A2D1B", PatternFill("solid", fgColor="6B8E3D")
COLOUR = {READY: "DCEBC8", TEAM: "FCE8B2", LATER: "F6CFC6"}
edge = Border(bottom=Side(style="thin", color="E3D5B8"))
wb = Workbook()
wb.remove(wb.active)
for title, (head, widths, rows) in SHEETS.items():
    ws = wb.create_sheet(title)
    top = 1
    if title == "Start here":
        ws["A1"], ws["A2"] = "Spriglet: how the game works", "Rules from 24 December 2026. (guess) means a starting value. Nothing has run in Second Life yet."
        ws["A1"].font, ws["A2"].font = Font(name="Arial", size=16, bold=True, color=INK), Font(name="Arial", size=10, color=INK)
        top = 4
    for j, (h, w) in enumerate(zip(head, widths), 1):
        c = ws.cell(top, j, h or None)
        c.font, c.fill, c.alignment = Font(name="Arial", bold=True, color="FFFFFF"), HEAD, Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[c.column_letter].width = w
    for i, r in enumerate(rows, top + 1):
        assert len(r) == len(head), r
        deep = max(-(-len(str(v)) // max(int(w * .95), 1)) for v, w in zip(r, widths))
        ws.row_dimensions[i].height = 8 + 14 * max(deep, 1)
        for j, v in enumerate(r, 1):
            c = ws.cell(i, j, None if v == "" else round(v, 1) if isinstance(v, float) else v)
            c.font, c.border = Font(name="Arial", size=10, bold=j == 1, color=INK), edge
            c.alignment = Alignment(vertical="center", wrap_text=True, horizontal="left")
            if isinstance(v, float):
                c.number_format = "0.0"
            if v in COLOUR:
                c.fill = PatternFill("solid", fgColor=COLOUR[v])
    ws.freeze_panes = ws.cell(top + 1, 2)
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    if title in ("Behaviour", "What he says", "Objects and scripts"):
        ws.auto_filter.ref = f"A{top}:{ws.cell(top, len(head)).column_letter}{top + len(rows)}"
wb.save(OUT)
print({k: len(v[2]) for k, v in SHEETS.items()}, "film", clock)
