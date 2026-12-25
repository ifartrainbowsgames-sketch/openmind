// Spriglet pre-alpha, sg.look: colors, textures, eyes, sparkle and sounds. Root link (the body).
// It shows what sg.net wrote to linkset data and never moves a link. That is sg.life's job.
// It also tells his owner in chat how to win his trust, what a friend can do and that a baby comes. sg.menu has no memory left for that.
// Builder command, owner only, for a blank frog: /7340 demo adult f BC05 PT03 GL02 ducky_hat

// ==== ART CONFIG. Replace TEXTURE_BLANK with uploaded texture UUIDs. T_SKIN is art/alpha/textures/skin.png, and so on. ====
// A see-through layer stays hidden while its texture is blank, or it would cover him
string T_SKIN = TEXTURE_BLANK;
string T_BELLY = TEXTURE_BLANK;
string T_FEET = TEXTURE_BLANK;
string T_TAILS = TEXTURE_BLANK;
string T_EYELIDS = TEXTURE_BLANK;
string T_EYES_A = TEXTURE_BLANK;
string T_EYES_B = TEXTURE_BLANK;
string T_PATTERN_SPOTS = TEXTURE_BLANK;
string T_PATTERN_CLEAR = TEXTURE_BLANK;
string T_PATTERN_FRECKLES = TEXTURE_BLANK;
string T_PATTERN_BANDS = TEXTURE_BLANK;
string T_PATTERN_HEARTS = TEXTURE_BLANK;
string T_PATTERN_STARS = TEXTURE_BLANK;
string T_PATTERN_STRAWBERRY = TEXTURE_BLANK;
string T_PATTERN_GALAXY = TEXTURE_BLANK;
string T_GLITTER = TEXTURE_BLANK;
string T_GLITTER_RAINBOW = TEXTURE_BLANK;
string T_YOUNG_TAIL = TEXTURE_BLANK;
string T_YOUNG_SPARKLE = TEXTURE_BLANK;
string T_YOUNG_SPARKLE_RAINBOW = TEXTURE_BLANK;
string T_JELLY = TEXTURE_BLANK;
string T_WEAR = TEXTURE_BLANK;
string T_SPEECH = TEXTURE_BLANK; // speech bubble. Without it he talks in plain words
list VOICES = ["", "", "", ""]; // sound UUIDs, VO01 to VO04
string POP = ""; // sound UUID, when the jelly bubble bursts
// ==== END OF ART CONFIG ====

// ==== From art/alpha/look_table.json, in the order of the alleles. tools/check_lsl.py compares them. ====
list PATTERNS = [T_PATTERN_SPOTS, T_PATTERN_CLEAR, T_PATTERN_FRECKLES, T_PATTERN_BANDS, T_PATTERN_HEARTS, T_PATTERN_STARS, T_PATTERN_STRAWBERRY, T_PATTERN_GALAXY];
list EYES = [T_EYES_A, T_EYES_A, T_EYES_A, T_EYES_A, T_EYES_B, T_EYES_B, T_EYES_B, T_EYES_B]; // column: eye color, row: pupil
list GLITTERS = [TEXTURE_BLANK, T_GLITTER, T_GLITTER, T_GLITTER_RAINBOW];
list SPARKLES = [T_YOUNG_SPARKLE, T_YOUNG_SPARKLE, T_YOUNG_SPARKLE, T_YOUNG_SPARKLE_RAINBOW];
list SKIN = [<0.7527, 0.6998, 0.2943>, <0.9708, 0.8212, 0.3979>, <0.9232, 0.5551, 0.4554>, <0.5542, 0.7593, 0.7496>,
    <0.7247, 0.6472, 0.875>, <0.9996, 0.6399, 0.7577>, <0.9709, 0.9822, 0.958>, <0.3343, 0.3526, 0.5386>];
list MARK = [<0.9255, 0.7608, 0.3725>, <0.9804, 0.9137, 0.6902>, <0.9647, 0.7882, 0.6431>, <0.7765, 0.8784, 0.8157>,
    <0.902, 0.8392, 0.949>, <1.0, 0.8588, 0.902>, <0.6627, 0.749, 0.8471>, <0.6627, 0.7059, 0.9176>];
list INK = [<0.3725, 0.2902, 0.0941>, <0.5412, 0.3529, 0.1255>, <0.4784, 0.1961, 0.1333>, <0.1843, 0.3333, 0.3765>,
    <0.2902, 0.2078, 0.4196>, <0.5412, 0.2, 0.3333>, <0.4196, 0.4157, 0.4706>, <0.1098, 0.1137, 0.2275>];
list BELLY = [<0.9843, 0.8627, 0.6824>, <0.9882, 0.7765, 0.6745>, <0.8118, 0.9176, 0.7765>, <0.7961, 0.8902, 0.9569>];
list SHINE = [<0.9098, 0.9412, 1.0>, <1.0, 0.8314, 0.3686>, <1.0, 0.949, 0.9843>, <1.0, 1.0, 1.0>];
list CLOTHES = ["strawberry_hat", "garden_hat", "ducky_hat", "wizard_hat", "sheriff_hat", "propeller_cap"]; // faces 0 to 5 of sg_wear
vector WHITE = <1.0, 1.0, 1.0>;
// Frames of the eyelid sheet, 8 x 4. 0 to 23 is the blink
integer SLEEPING = 24;
integer HAPPY = 25;
integer SLEEPY = 26;
integer SAD = 29;
integer SQUINT = 30;

integer CMD_CH = 7340;
integer TO_FROG = 7340219; // link messages for sg.life, sg.look and sg.menu

list STAGES = ["jelly", "baby", "kid", "adult"];
list GENES = ["BC", "BL", "PT", "ES", "EC", "PU", "FT", "TL", "GL", "VO"];
list PARTS = ["sg_eyes", "sg_arm_l", "sg_arm_r", "sg_wear", "sg_tail", "sg_young", "sg_leaf"];

list gLinks;         // link numbers in the order of PARTS, 0 if missing
list gGenes;         // allele numbers from 0, in the order of GENES
integer gStage = -1; // place in STAGES, -1 for a blank
list gState;         // sg.state, see sg.net
integer gLid = -1;   // still eyelid frame, -1 while he blinks
integer gMoodEnds;
integer gTalking;
integer gAsleep;     // grown up without a home
integer gPopped;     // particles to clear
integer gTrust = -1; // trust level his owner knows about, -1 after a reset

integer gene(string name) { return llList2Integer(gGenes, llListFindList(GENES, [name])); }

findParts()
{
    gLinks = [];
    integer p;
    for (p = 0; p < 7; ++p)
    {
        integer found;
        integer i;
        for (i = llGetNumberOfPrims(); i > 1; --i)
            if (llGetLinkName(i) == llList2String(PARTS, p)) found = i;
        gLinks += found;
    }
}

// Reads linkset data. A blank frog has none.
load()
{
    gStage = -1;
    gGenes = [];
    gState = [];
    if (llLinksetDataRead("sg.id") != "" || llLinksetDataRead("sg.demo") != "")
    {
        gState = llParseStringKeepNulls(llLinksetDataRead("sg.state"), ["|"], []);
        gStage = llListFindList(STAGES, [llList2String(gState, 2)]);
        if (gStage < 0) gStage = 0; // a stage this script does not know, or none yet
        gAsleep = gStage == 3 && llLinksetDataRead("sg.id") != "" && llLinksetDataRead("sg.home") == "";
    }
    string look = llLinksetDataRead("sg.look");
    integer i;
    for (i = 0; i < 10; ++i)
    {
        integer allele;
        string value = llJsonGetValue(look, [llList2String(GENES, i)]);
        if (gStage >= 0 && value != JSON_INVALID) allele = (integer)llGetSubString(value, 2, -1) - 1;
        if (allele < 0) allele = 0;
        gGenes += allele;
    }
}

// Parameters for one face, or nothing if this link has no such face or a see-through layer has no texture yet
list face(integer link, integer side, string texture, vector tint, integer mode)
{
    if (side >= llGetLinkNumberOfSides(link) || (mode != PRIM_ALPHA_MODE_NONE && texture == TEXTURE_BLANK)) return [];
    return [PRIM_COLOR, side, tint, 1.0, PRIM_TEXTURE, side, texture, <1.0, 1.0, 0.0>, ZERO_VECTOR, 0.0, PRIM_ALPHA_MODE, side, mode, 128];
}

// The same for one cell of a sheet. Column and row count from the top left
list cell(integer link, integer side, string texture, vector tint, integer mode, integer column, integer row, integer columns, integer rows)
{
    vector size = <1.0 / columns, 1.0 / rows, 0.0>;
    list out = face(link, side, texture, tint, mode);
    if (out == []) return [];
    return out + [PRIM_TEXTURE, side, texture, size, <(column + 0.5) * size.x - 0.5, 0.5 - (row + 0.5) * size.y, 0.0>, 0.0];
}

vector skinTint()
{
    if (gStage < 0) return WHITE; // blank
    return llList2Vector(SKIN, gene("BC"));
}

lids()
{
    integer link = llList2Integer(gLinks, 0);
    if (!link) return;
    integer side = 3 + gene("ES");
    integer frame = gLid;
    if (gStage < 1 || gAsleep) frame = SLEEPING;
    if (frame < 0)
    {
        frame = 0; // open, for a viewer that does not animate
        llSetLinkTextureAnim(link, ANIM_ON | LOOP, side, 8, 4, 0.0, 24.0, 8.0);
    }
    else llSetLinkTextureAnim(link, FALSE, side, 8, 4, 0.0, 0.0, 1.0);
    llSetLinkPrimitiveParamsFast(link, cell(link, side, T_EYELIDS, skinTint(), PRIM_ALPHA_MODE_MASK, frame % 8, frame / 8, 8, 4));
}

setLid(integer frame, integer seconds)
{
    gMoodEnds = 0;
    if (seconds)
    {
        gMoodEnds = llGetUnixTime() + seconds;
        llSetTimerEvent((float)seconds);
    }
    if (frame == gLid) return;
    gLid = frame;
    lids();
}

// The eyes he has when nothing special happens. A lasting mood takes turns with blinking, or he would stare
everydayEyes()
{
    integer frame = -1;
    if (gStage >= 1)
    {
        if (llList2String(gState, 7) == "1" || (integer)llList2String(gState, 6) < 30) frame = SAD; // sick or hungry
        else if ((integer)llList2String(gState, 5) < 2) frame = SQUINT; // shy or curious
    }
    if (frame < 0) setLid(-1, 0);
    else if (gLid == frame) setLid(-1, 10);
    else setLid(frame, 10);
}

list bubble(integer link)
{
    if (!gTalking) return [];
    return face(link, 1, T_SPEECH, WHITE, PRIM_ALPHA_MODE_NONE) + [PRIM_FULLBRIGHT, 1, TRUE];
}

showLook()
{
    vector skin = skinTint();
    vector ink = llList2Vector(INK, gene("BC"));
    vector mark = llList2Vector(MARK, gene("BC"));
    vector belly = llList2Vector(BELLY, gene("BL"));
    vector shine = llList2Vector(SHINE, gene("GL"));
    string pattern = llList2String(PATTERNS, gene("PT"));
    if (gStage < 1) pattern = T_PATTERN_CLEAR; // only the blush
    string glitter = llList2String(GLITTERS, gene("GL"));
    string sparkle = llList2String(SPARKLES, gene("GL"));

    integer me = llGetLinkNumber(); // 0 without other links, otherwise 1
    list params = [PRIM_COLOR, ALL_SIDES, WHITE, 0.0];
    params += face(me, 0, T_SKIN, skin, PRIM_ALPHA_MODE_NONE);
    params += face(me, 1, T_BELLY, belly, PRIM_ALPHA_MODE_BLEND);
    params += face(me, 2, pattern, mark, PRIM_ALPHA_MODE_BLEND);
    params += face(me, 3, TEXTURE_BLANK, ink, PRIM_ALPHA_MODE_NONE);
    if (gStage >= 1) params += face(me, 4, glitter, shine, PRIM_ALPHA_MODE_BLEND);
    params += [PRIM_FULLBRIGHT, 4, TRUE];
    if (gStage >= 1) params += face(me, 5 + gene("FT"), T_FEET, WHITE, PRIM_ALPHA_MODE_NONE);
    integer worn = llListFindList(CLOTHES, [llList2String(gState, 12)]);

    integer p;
    for (p = 0; p < 7; ++p)
    {
        integer link = llList2Integer(gLinks, p);
        if (link)
        {
            params += [PRIM_LINK_TARGET, link, PRIM_COLOR, ALL_SIDES, WHITE, 0.0];
            if (p == 0) params += cell(link, gene("ES"), llList2String(EYES, gene("EC")), WHITE, PRIM_ALPHA_MODE_NONE, gene("EC") % 4, gene("PU"), 4, 4);
            else if (p < 3 && gStage >= 1)
            {
                params += face(link, 0, T_SKIN, skin, PRIM_ALPHA_MODE_NONE);
                params += face(link, 1, TEXTURE_BLANK, ink, PRIM_ALPHA_MODE_NONE);
            }
            else if (p == 3 && gStage >= 1 && worn >= 0) params += face(link, worn, T_WEAR, WHITE, PRIM_ALPHA_MODE_NONE);
            else if (p == 4 && gStage >= 2) params += face(link, gene("TL"), T_TAILS, WHITE, PRIM_ALPHA_MODE_NONE);
            else if (p == 5 && gStage < 2)
            {
                params += face(link, 0, T_YOUNG_TAIL, skin, PRIM_ALPHA_MODE_NONE);
                params += face(link, 1, TEXTURE_BLANK, ink, PRIM_ALPHA_MODE_NONE);
                if (gStage < 1) params += face(link, 2, T_JELLY, WHITE, PRIM_ALPHA_MODE_BLEND);
                params += face(link, 3, sparkle, shine, PRIM_ALPHA_MODE_BLEND);
                params += [PRIM_FULLBRIGHT, 3, TRUE];
                params += face(link, 4, T_YOUNG_TAIL, skin, PRIM_ALPHA_MODE_BLEND);
            }
            else if (p == 6)
            {
                if (gStage < 2 && !gTalking) params += face(link, 0, T_TAILS, WHITE, PRIM_ALPHA_MODE_NONE); // the leaf is on the tail sheet
                params += bubble(link);
            }
            if (p == 5) llSetLinkTextureAnim(link, (ANIM_ON | LOOP) * (gStage < 2), 3, 2, 2, 0.0, 4.0, 5.0);
        }
    }
    llSetLinkPrimitiveParamsFast(LINK_THIS, params);
    lids();
}

voice()
{
    string sound = llList2String(VOICES, gene("VO"));
    if (sound != "" && gStage >= 1) llPlaySound(sound, 0.5);
}

// The bubble bursts and the finished baby sits there
pop()
{
    gPopped = TRUE;
    llSetTimerEvent(3.0);
    llParticleSystem([PSYS_SRC_PATTERN, PSYS_SRC_PATTERN_EXPLODE, PSYS_PART_FLAGS, PSYS_PART_INTERP_COLOR_MASK | PSYS_PART_INTERP_SCALE_MASK | PSYS_PART_EMISSIVE_MASK,
        PSYS_PART_START_COLOR, <0.85, 0.95, 1.0>, PSYS_PART_END_COLOR, <1.0, 1.0, 1.0>, PSYS_PART_START_ALPHA, 0.8, PSYS_PART_END_ALPHA, 0.0,
        PSYS_PART_START_SCALE, <0.05, 0.05, 0.0>, PSYS_PART_END_SCALE, <0.04, 0.04, 0.0>, PSYS_PART_MAX_AGE, 1.2,
        PSYS_SRC_BURST_PART_COUNT, 24, PSYS_SRC_BURST_RATE, 0.1, PSYS_SRC_BURST_RADIUS, 0.08,
        PSYS_SRC_BURST_SPEED_MIN, 0.15, PSYS_SRC_BURST_SPEED_MAX, 0.4, PSYS_SRC_ACCEL, <0.0, 0.0, -0.2>, PSYS_SRC_MAX_AGE, 0.3]);
    if (POP != "") llPlaySound(POP, 0.7);
    llOwnerSay("Pop! Your baby is ready: " + llList2String(gState, 0) + ".");
}

// For his owner, in chat: once how to win his trust, and later each new level
tell()
{
    if (gStage < 1 || gAsleep || llLinksetDataRead("sg.id") == "") return;
    string name = llList2String(gState, 0);
    integer level = (integer)llList2String(gState, 5);
    if (level < 2 && llLinksetDataRead("sg.hi") != (string)llGetOwner())
    {
        llLinksetDataWrite("sg.hi", (string)llGetOwner());
        llOwnerSay("I am " + name + ", and I am shy. Three gifts a day win my trust: touch me and choose Feed, "
            + "or put a caught bug or a hat next to me. After about four days we are friends.");
    }
    if (gTrust >= 0 && level > gTrust) llOwnerSay(name + llList2String([" is curious now and looks out at you.",
        " is your friend now and comes out! A boy and a girl who are both grown up and your friends can have a baby: touch one of them at home and choose Breed.",
        " is your best friend now. Best friends tell secrets.", " is family now and calls you by your name."], level - 1));
    gTrust = level;
}

// Shows any look on a blank frog, before there is a server. It ends with a reset or a rez.
demo(list words)
{
    if (llLinksetDataRead("sg.id") != "")
    {
        llOwnerSay("Demo is only for a blank frog.");
        return;
    }
    string look = "{}";
    string worn;
    integer i;
    for (i = 3; i < llGetListLength(words); ++i)
    {
        string allele = llToUpper(llList2String(words, i));
        if (llStringLength(allele) > 4) worn = llToLower(allele);
        else look = llJsonSetValue(look, [llGetSubString(allele, 0, 1)], allele);
    }
    llLinksetDataWrite("sg.demo", "1");
    llLinksetDataWrite("sg.look", look);
    llLinksetDataWrite("sg.state", "Demo|" + llList2String(words, 2) + "|" + llList2String(words, 1) + "|0|10|2|80|0|demo|0|0|0|" + worn + "|0|3|" + worn);
    llMessageLinked(LINK_THIS, TO_FROG, "STATE", NULL_KEY);
}

default
{
    state_entry()
    {
        if (llLinksetDataRead("sg.demo") != "")
        {
            llLinksetDataDelete("sg.demo");
            if (llLinksetDataRead("sg.id") == "")
            {
                llLinksetDataDelete("sg.look");
                llLinksetDataDelete("sg.state");
            }
            llMessageLinked(LINK_THIS, TO_FROG, "STATE", NULL_KEY);
        }
        llListen(CMD_CH, "", llGetOwner(), "");
        llParticleSystem([]); // particles survive a reset and a take
        findParts();
        load();
        showLook();
        everydayEyes();
    }

    on_rez(integer start) { llResetScript(); }

    changed(integer change)
    {
        if (change & (CHANGED_OWNER | CHANGED_LINK)) llResetScript();
    }

    listen(integer channel, string name, key id, string message)
    {
        list words = llParseString2List(llToLower(message), [" "], []);
        if (llList2String(words, 0) == "demo") demo(words);
    }

    link_message(integer sender, integer number, string text, key id)
    {
        if (number != TO_FROG) return;
        list words = llParseStringKeepNulls(text, ["|"], []);
        string verb = llList2String(words, 0);
        if (verb == "STATE")
        {
            integer before = gStage;
            load();
            showLook();
            if (!gMoodEnds) everydayEyes();
            if (before == 0 && gStage == 1) pop();
        }
        else if (verb == "GIFT")
        {
            load();
            voice();
            if (llList2String(words, 2) == "wear" || llList2String(words, 3) == "moth") setLid(HAPPY, 10);
            else setLid(SLEEPY, 20); // full and content
        }
        else if (verb == "HOME")
        {
            load();
            lids();
        }
        else if (verb == "WORE")
        {
            load();
            showLook();
            setLid(HAPPY, 10);
        }
        else if (verb == "TALK" && T_SPEECH != TEXTURE_BLANK)
        {
            gTalking = (integer)llList2String(words, 1);
            integer link = llList2Integer(gLinks, 6);
            if (!link) return;
            llMessageLinked(LINK_THIS, TO_FROG, "BUBBLE|" + (string)gTalking, NULL_KEY); // sg.life sets it up, sg.menu writes on it
            showLook();
        }
        else if (verb == "VOICE") voice();
        else if (verb == "BRED")
        {
            string child = "boy";
            if (llList2String(words, 2) == "f") child = "girl";
            llOwnerSay("A baby " + child + ": " + llList2String(words, 1) + "! A bubble arrives in your inventory soon. Put it down near your home. "
                + "In a week the little one is grown up and needs a free place in a home. The Coin shop has more homes.");
        }
        if (verb == "STATE" || verb == "GIFT" || verb == "HOME" || verb == "WORE") tell();
    }

    timer()
    {
        llSetTimerEvent(0.0);
        if (gPopped) // or everybody who arrives later sees the burst again
        {
            gPopped = FALSE;
            llParticleSystem([]);
        }
        integer left = gMoodEnds - llGetUnixTime();
        if (gMoodEnds && left > 0) llSetTimerEvent((float)left);
        else if (gMoodEnds) everydayEyes();
    }
}
