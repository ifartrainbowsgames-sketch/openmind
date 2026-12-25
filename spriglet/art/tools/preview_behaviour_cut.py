"""Adds captions, house tags and speech to the frames of preview_behaviour.py, in film order.

    python tools/preview_behaviour_cut.py FRAME_FOLDER FILM_FOLDER
"""
import sys
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SRC, DST = Path(sys.argv[1]), Path(sys.argv[2])
FPS = 20
F = "C:/Windows/Fonts/"
BROWN, SOFT, CREAM, RED = (74, 45, 27), (120, 88, 58), (255, 250, 236), (200, 62, 52)
IN, OUT = ("In his house: animesh", (126, 92, 168)), ("Outside: normal mesh, about 5 prims", (74, 128, 66))
# segment, seconds, title, line below, tag, speech: (from, to, text, x, y of the bubble's tip)
FILM = [
    ("title", 2.5, "", "", None, []),
    ("jelly", 4, "Day 0 to 2: the bubble", "He sleeps on his lily leaf. The bubble wobbles.", None, []),
    ("pop", 3.5, "Day 2: pop!", "The bubble bursts and the finished baby is there.", None, []),
    ("baby", 4, "Day 2 to 5: baby", "Breathes, blinks and looks around. Does not hop yet.", None, []),
    ("kid", 3, "Day 5 to 7: kid", "Bigger. The glitter tail turns into his own tail.", None, []),
    ("shy", 4, "Shy: 0 gifts", "Hides and peeks around the door with one eye.", IN, [(1.0, 3.7, "I am not here.", 560, 300)]),
    ("firstgift", 5, "Gifts build trust", "Food or something to wear. Three a day count.", IN, [(.2, 1.4, "Hmpf. Is that berry for me?", 560, 300), (3.3, 4.9, "Put it down. Step back. More.", 560, 300)]),
    ("curious", 4.5, "Curious: 3 gifts", "The door opens. He stares, but stays inside.", IN, [(1.7, 4.3, "I am watching you. Very seriously.", 600, 280)]),
    ("leaves", 5.5, "Friend: 10 gifts", "He trusts you now and leaves the house.", "swap", []),
    ("daily", 7.4, "Every day", "Breathes, looks around, wiggles his tail and hops.", OUT, []),
    ("wave", 3.2, "A visitor touches him", "He waves.", OUT, []),
    ("cuddle", 3, "You cuddle him", "He bounces and shows a heart.", OUT, [(.5, 2.8, "heart", 640, 80)]),
    ("food", 4.8, "Food", "He eats it and gets sleepy eyes.", OUT, [(2.4, 4.7, "I ate it so fast I forgot it.", 720, 250)]),
    ("clothes", 4.5, "Something to wear", "Happy eyes. You cannot see the hat on him yet.", OUT, [(2.0, 4.4, "Am I fancy now?", 720, 250)]),
    ("hungry", 3.5, "Hungry", "Sad eyes, but no words. After about 2 days without food.", OUT, []),
    ("sick", 5, "Sick", "After 5 days without food. Soup heals him. He never dies.", OUT, [(3.0, 4.9, "I am very brave. Is there more soup?", 720, 250)]),
    ("pair", 4.5, "A boy and a girl", "Both grown up, both yours. Three babies each in a lifetime.", OUT, []),
    ("child", 3.5, "A new bubble", "The little one gets looks from both parents.", OUT, []),
    ("family", 4.5, "Family: 50 gifts", "He knows your name now.", OUT, [(.8, 4.3, "If I had one berry, I'd give you half.", 480, 455)]),
]


def font(size, bold=True):
    return ImageFont.truetype(F + ("comicbd.ttf" if bold else "comic.ttf"), size)


def speech(im, d, text, x, y):
    if text == "heart":
        d.text((x, y), "♥", font=ImageFont.truetype(F + "seguisym.ttf", 84), fill=RED, anchor="mm", stroke_width=5, stroke_fill="white")
        return
    f = font(30)
    w = d.textlength(text, font=f)
    left = min(max(x - w / 2 + 170, 30), 1250 - w - 50)
    box = (left, y - 190, left + w + 50, y - 116)
    root = min(max(x + 40, box[0] + 40), box[2] - 70)
    d.rounded_rectangle(box, 26, fill="white", outline=BROWN, width=5)
    d.polygon([(root, box[3] - 5), (x, y), (root + 34, box[3] - 5)], fill="white")
    d.line([(root, box[3] - 3), (x, y), (root + 34, box[3] - 3)], fill=BROWN, width=5, joint="curve")
    d.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2 - 2), text, font=f, fill=BROWN, anchor="mm")


def frame(job):
    n, path, t, title, line, tag, says = job
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    if title:
        w = max(d.textlength(title, font=font(38)), d.textlength(line, font=font(25, False))) + 60
        d.rounded_rectangle((28, 596, 28 + w, 700), 24, fill=CREAM, outline=BROWN, width=4)
        d.text((58, 602), title, font=font(38), fill=BROWN)
        d.text((58, 655), line, font=font(25, False), fill=SOFT)
    else:
        d.rounded_rectangle((330, 580, 950, 700), 28, fill=CREAM, outline=BROWN, width=4)
        d.text((640, 618), "Spriglet", font=font(50), fill=BROWN, anchor="mm")
        d.text((640, 669), "Everything he does. A preview, not Second Life", font=font(23, False), fill=SOFT, anchor="mm")
    if tag:
        text, colour = (IN if t < 1.5 else OUT) if tag == "swap" else tag
        w = d.textlength(text, font=font(24))
        d.rounded_rectangle((1252 - w - 40, 22, 1252, 68), 22, fill=colour)
        d.text((1252 - w - 20, 28), text, font=font(24), fill="white")
    for a, b, text, x, y in says:
        if a <= t < b:
            speech(im, d, text, x, y)
    im.save(DST / f"f{n:05d}.jpg", quality=95, subsampling=0)


if __name__ == "__main__":
    DST.mkdir(exist_ok=True)
    jobs = []
    for name, seconds, *rest in FILM:
        for i in range(round(seconds * FPS)):
            p = SRC / f"{name}_{i:04d}.png"
            if "--partial" in sys.argv and not p.exists():
                continue
            jobs.append((len(jobs), p, i / FPS, *rest))
    with Pool(8) as pool:
        pool.map(frame, jobs, 16)
    print(len(jobs), "frames", len(jobs) / FPS, "seconds")
