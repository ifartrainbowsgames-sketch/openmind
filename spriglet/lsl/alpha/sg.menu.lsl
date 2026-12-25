// Spriglet pre-alpha, sg.menu: touch, menus, name tag, and everything he says. Root link (the body).
// He talks after a gift that the server counted, and now and then he shows that he is hungry or sick.

integer SG_CH = -7340217;
integer TO_NET = 7340218;
integer TO_FROG = 7340219; // link messages for sg.life, sg.look and sg.menu
integer WIDTH = 24;        // letters in a line of the bubble

// When he says it, the line, two answers, what he says then.
// From docs/spriglet/family-trust-plan.md, with bugs for berries, and lines for bubble, pop, moth and the last baby.
list LINES = [
    "shy", "Hmpf. Is that bug for me?", "Yes, for you", "Maybe...", "Put it down. Step back. More.",
    "shy", "I am not here.", "Who said that?", "Okay, bye", "The leaf said it.",
    "curious", "I am watching you. Very seriously.", "I am nice!", "Stare back", "You blinked. I win.",
    "any", "WAAAH! A big monster is outside!", "Hide with me!", "I protect you!", "Oh. It was a snail.",
    "any", "The moon is following me.", "Wave at it", "Run!", "It waved back!",
    "any", "I counted my toes. Too many.", "Count again", "Share them", "Now I have even more.",
    "any", "Do NOT look behind the house.", "Look", "Do not look", "It was my snack pile.",
    "food", "Is there more? Asking for a friend.", "Who is it?", "No", "The friend is my belly.",
    "food", "I ate it so fast I forgot it.", "Try slowly", "Again!", "Nope. Forgot again.",
    "food", "This bug looked at me first.", "It did!", "Bugs can't look", "I won the staring game.",
    "food", "My belly says thank you. *blorp*", "Blorp!", "Excuse you", "Blorp means love.",
    "food", "It tickled all the way down.", "Hihi!", "Chew next time", "Chew? What is chew?",
    "moth", "A MOTH! Fluffy AND crunchy!", "Your favourite!", "Is it good?", "I would hug it. Too late.",
    "wear", "Am I fancy now?", "Very fancy", "A bit silly", "Fancy AND silly!",
    "wear", "Who is that handsome frog?", "It's you!", "No idea", "I want his hat.",
    "wear", "This hat makes me 3 cm taller.", "So tall!", "Measure it", "I am basically a tree.",
    "wear", "I will never take this off. Ever.", "Promise?", "And in the bath?", "Especially in the bath.",
    "night", "The dark ate my shadow.", "We find it", "Leave it", "It was under me.",
    "morning", "I slept so hard I got tired.", "Sleep more", "Wake up!", "Zzz... I am awake.",
    "soup", "I am very brave. Is there more soup?", "More soup", "So brave!", "Braver with soup.",
    "best", "Secret: I am the big monster.", "I knew it!", "WAAAH!", "Rawr. *hides*",
    "family", "If I had one bug, I'd give you half.", "Aww!", "Which half?", "The smaller half.",
    "bubble", "Zzz... five more minutes... zzz...", "Sleep well", "Psst!", "Zzz... no frog here... zzz...",
    "bubble", "*blub*", "Blub?", "*knock*", "*blub blub*",
    "pop", "POP! Was that me?", "That was you!", "Hello, you!", "I meant to do that.",
    "friend", "I decided. You are my friend now.", "Yay!", "Finally!", "I knew it before you did.",
    "last", "That was my last baby. I am old and wise now.", "Very wise", "Very old", "Wise enough to nap."];

list CLOTHES = ["strawberry_hat", "Strawberry", "garden_hat", "Garden", "ducky_hat", "Ducky",
    "wizard_hat", "Wizard", "sheriff_hat", "Sheriff", "propeller_cap", "Propeller"];

list gState;    // sg.state, see sg.net. Empty for a blank
integer gDead;
integer gFace;   // his name and words without a picture float above the eyes, because their box reaches higher than the body's
integer gLeaf;   // carries the speech bubble
integer gBubble; // it is up
string gHelp;
string gSay;
integer gSayEnds;
integer gLine = -1; // waiting for the owner's answer to this one
integer gSignAt;    // next time he may show that he is hungry
integer gOld;       // he has talked about his last baby
string gBlank;      // what a blank shows

integer gMenuCh;
integer gListen;
integer gMenuEnds;
list gPartners; // animal_id, name
string gPartner;

frog(string text) { llMessageLinked(LINK_THIS, TO_FROG, text, NULL_KEY); }

net(string text) { llMessageLinked(LINK_THIS, TO_NET, text, NULL_KEY); }

load()
{
    gState = [];
    if (llLinksetDataRead("sg.id") != "" || llLinksetDataRead("sg.demo") != "")
        gState = llParseStringKeepNulls(llLinksetDataRead("sg.state"), ["|"], []);
}

// Grown up without a place in a home: he sleeps
integer homeless() { return llList2String(gState, 2) == "adult" && llLinksetDataRead("sg.id") != "" && llLinksetDataRead("sg.home") == ""; }

string near(integer at) { return llList2String(llParseString2List(llLinksetDataRead("sg.near"), ["|"], []), at); }

// His own home speaks within 20 meters. For a little one any home of his owner
integer atHome() { return llGetUnixTime() - (integer)near(0) < 200; }

string mood()
{
    if (homeless()) return "asleep, I need a home";
    if (llList2String(gState, 7) == "1") return "sick";
    if (llList2String(gState, 2) == "jelly") return "sleepy";
    if ((integer)llList2String(gState, 6) < 30) return "hungry";
    return "calm";
}

// ---- Words

showText()
{
    string text;
    if (gHelp != "") text = gHelp;
    else if (gSay != "") text = gSay;
    else if (gState == []) text = gBlank;
    else if (llLinksetDataRead("sg.tag") != "off")
    {
        text = llList2String(gState, 0) + " ♂";
        if (llList2String(gState, 1) == "f") text = llList2String(gState, 0) + " ♀";
    }
    if (gHelp == "" && gSay == "" && homeless()) text += "\nZzz... I need a home";
    string words;
    if (gBubble && gHelp == "" && gSay != "")
    {
        words = text;
        text = "";
    }
    list params = [PRIM_TEXT, text, <1.0, 1.0, 1.0>, 1.0];
    if (gLeaf) params += [PRIM_LINK_TARGET, gLeaf, PRIM_TEXT, words, <0.25, 0.16, 0.12>, 1.0];
    llSetLinkPrimitiveParamsFast(gFace, params);
}

// Wakes up only while something is about to change
nextWake()
{
    if (gSay != "" || gListen) llSetTimerEvent(2.0);
    else llSetTimerEvent(0.0);
}

string wrap(string text)
{
    list words = llParseString2List(text, [" "], []);
    string out;
    integer used;
    integer i;
    for (i = 0; i < llGetListLength(words); ++i)
    {
        string word = llList2String(words, i);
        integer size = llStringLength(word);
        if (used && used + size >= WIDTH)
        {
            out += "\n";
            used = 0;
        }
        else if (used) out += " ";
        out += word;
        used += size + 1;
    }
    return out;
}

say(string text, integer seconds)
{
    if (gSay == "") frog("TALK|1");
    gSay = wrap(text);
    gSayEnds = llGetUnixTime() + seconds;
    showText();
    nextWake();
}

hush()
{
    if (gSay != "") frog("TALK|0");
    gSay = "";
    showText();
}

// ---- Menus

openMenu()
{
    if (!gListen)
    {
        gMenuCh = -10000 - (integer)llFrand(2000000000.0);
        gListen = llListen(gMenuCh, "", llGetOwner(), "");
    }
    gMenuEnds = llGetUnixTime() + 90;
    nextWake();
}

menu(string text, list buttons)
{
    openMenu();
    llDialog(llGetOwner(), text, buttons, gMenuCh);
}

// May this line be said now? 3 was written for this moment, 2 fits, 1 only when nothing better is left
integer fits(string who, integer level, string what)
{
    if (who == what && llListFindList(["bubble", "pop", "friend", "last", "moth", "soup"], [who]) >= 0) return 3;
    if (what == "bubble" || what == "pop" || what == "last") return 0;
    if (who == "any" || who == what || (who == "food" && (what == "soup" || what == "moth"))) return 2;
    if (who == "shy") return 1 + (level == 0);
    if (who == "curious") return 1 + (level == 1);
    if (who == "best") return 2 * (level >= 3);
    if (who == "family") return 2 * (level >= 4);
    vector sun = llGetSunDirection();
    if (who == "night") return 2 * (sun.z < 0.0);
    if (who == "morning") return 2 * (sun.z > 0.0 && sun.z < 0.4 && sun.x > 0.0);
    return 0;
}

// At least 11 lines are allowed after any gift, so one is always fresh. The lines for one moment may come again.
integer choose(integer level, string what, list recent)
{
    integer wanted;
    for (wanted = 3; wanted > 0; --wanted)
    {
        list pool;
        integer i;
        for (i = llGetListLength(LINES) / 5 - 1; i >= 0; --i)
            if (llListFindList(recent, [(string)i]) < 0 && fits(llList2String(LINES, i * 5), level, what) == wanted) pool += i;
        integer count = llGetListLength(pool);
        if (count) return llList2Integer(pool, (integer)llFrand((float)count));
    }
    return -1;
}

talk(string what)
{
    integer level = (integer)llList2String(gState, 5);
    list recent = llParseString2List(llLinksetDataRead("sg.last"), ["|"], []);
    gLine = choose(level, what, recent);
    if (gLine < 0) return;
    llLinksetDataWrite("sg.last", llDumpList2String(llList2List((string)gLine + recent, 0, 9), "|"));
    string text = llList2String(LINES, gLine * 5 + 1);
    if (level == 4) text = llGetDisplayName(llGetOwner()) + "! " + text; // family uses your name
    say(text, 15);
    frog("VOICE");
    menu("\n" + text, llList2List(LINES, gLine * 5 + 2, gLine * 5 + 3));
}

// He has just become a friend. sg.look tells his owner what that means
integer friend(integer before) { return before < 2 && llList2String(gState, 5) == "2"; }

// Each parent says it once, whoever was asked for the baby
last()
{
    if (!gOld) talk("last");
    gOld = TRUE;
}

// Without a gift he only makes a small sound
sign()
{
    if (gState == [] || gSay != "" || gHelp != "" || llGetUnixTime() < gSignAt || llList2String(gState, 2) == "jelly" || homeless()) return;
    gSignAt = llGetUnixTime() + 1500;
    if (llList2String(gState, 7) == "1") say("*sniff* Soup?", 8);
    else if ((integer)llList2String(gState, 6) < 30) say("*rumble* Bug?", 8);
}

gift(list words, integer before)
{
    string kind = llList2String(words, 2);
    string code = llList2String(words, 3);
    string why = llList2String(words, 4);
    if (kind == "meal") return; // from the bowl, no reason to talk
    if (llList2String(words, 1) == "1")
    {
        if (llList2String(gState, 2) == "jelly") kind = "bubble";
        else if (code == "soup" || code == "moth") kind = code;
        else if (kind == "treat") kind = "food";
        if (friend(before)) kind = "friend";
        talk(kind);
    }
    else if (kind == "treat") say("I had enough treats today. Keep it!", 8);
    else if (kind != "wear") say("Burp. Thank you!", 8);
    else if (why == "HAVE_IT") llOwnerSay("I already have that. You keep it.");
    else llOwnerSay("Thank you! It is in my wardrobe. More trust only tomorrow, I had all my gifts for today.");
}

mainMenu()
{
    list buttons = ["Status", "Cuddle", "Feed", "Clothes"];
    if (homeless()) buttons = ["Status"];
    else if (llList2String(gState, 2) == "jelly") buttons = ["Status", "Cuddle"];
    // A baby needs two friends who live in a home nearby
    else if (llList2String(gState, 2) == "adult" && (integer)llList2String(gState, 5) > 1 && atHome()) buttons += "Breed";
    menu("\n" + llList2String(gState, 0), buttons + ["More"]);
}

moreMenu()
{
    list buttons = ["Tag off", "Refresh", "Let go"];
    if (llLinksetDataRead("sg.tag") == "off") buttons = ["Tag on", "Refresh", "Let go"];
    string text = "\nTo give me to a friend, take me into your inventory and pass me on. I will be shy there again.\nLet go: I hop away for good.";
    if (llLinksetDataRead("sg.und") != "")
    {
        buttons += "Send baby";
        text += "\nSend baby: another bubble, if you lost it.";
    }
    menu(text, buttons + ["Back"]);
}

string label(string code)
{
    integer at = llListFindList(CLOTHES, [code]);
    if (at < 0) return llGetSubString(code, 0, 22);
    return llList2String(CLOTHES, at + 1);
}

clothesMenu()
{
    list codes = llParseString2List(llList2String(gState, 15), [","], []);
    string worn = llList2String(gState, 12);
    list buttons;
    integer i;
    for (i = 0; i < llGetListLength(codes) && i < 10; ++i)
        if (llList2String(codes, i) != worn) buttons += label(llList2String(codes, i));
    string text = "\nNo clothes yet. Catch some, or put some down near me.";
    if (codes != []) text = "\nWhat shall I wear?";
    if (worn != "")
    {
        text = "\nI wear: " + label(worn);
        integer left = (integer)llList2String(gState, 13) - llGetUnixTime();
        if (left > 0) text += "\nIts boost lasts " + (string)(left / 86400 + 1) + " more days, while I wear it.";
        buttons += "Take off";
    }
    menu(text, buttons + ["Back"]);
}

string hours(integer seconds)
{
    if (seconds > 172800) return (string)(seconds / 86400 + 1) + " days";
    return (string)(seconds / 3600 + 1) + " hours";
}

string statusText()
{
    integer now = llGetUnixTime();
    integer grown = llList2String(gState, 2) == "adult";
    integer babies = (integer)llList2String(gState, 9);
    integer grow = (integer)llList2String(gState, 11) - now;
    integer rest = (integer)llList2String(gState, 10) - now;
    list who = ["boy", "grandpa"];
    if (llList2String(gState, 1) == "f") who = ["girl", "grandma"];
    string text = llList2String(gState, 0) + ", " + llList2String(who, grown && babies < 1);
    if (llList2String(gState, 7) == "1") text += "\nI am sick. Soup helps.";
    if (homeless()) text += "\nI am asleep. Put me near a home with a free place.";
    else if (grown && !atHome()) text += "\nMy home is not near.";
    text += "\nTummy: " + llList2String(gState, 6) + " of 100"
        + "\nTrust: " + llList2String(["shy", "curious", "friend", "best friend", "family"], (integer)llList2String(gState, 5))
        + " (" + llList2String(gState, 4) + ")\nGifts left today: " + llList2String(gState, 14) + "\nBabies left: " + (string)babies;
    if (llLinksetDataRead("sg.parents") != "") text += "\nParents: " + llLinksetDataRead("sg.parents");
    if (!grown && grow > 0) text += "\nGrown up in " + hours(grow);
    else if (babies > 0 && rest > 0) text += "\nNext baby in " + hours(rest);
    else if (babies > 0 && grown && (integer)llList2String(gState, 5) < 2) text += "\nBabies when we are friends";
    else if (babies > 0 && grown) text += "\nCan have a baby now";
    if (llLinksetDataRead("sg.und") != "") text += "\nA baby is on its way to your inventory.";
    return text;
}

answer(string button)
{
    if (gLine >= 0 && llListFindList(llList2List(LINES, gLine * 5 + 2, gLine * 5 + 3), [button]) >= 0)
    {
        say(llList2String(LINES, gLine * 5 + 4), 10);
        gLine = -1;
        frog("PLAY|wiggle");
    }
    else if (button == "Status") menu("\n" + statusText(), ["Back"]);
    else if (button == "Back") mainMenu();
    else if (button == "More") moreMenu();
    else if (homeless() && llListFindList(["Feed", "Clothes", "Take off", "Breed", "Yes"], [button]) >= 0) say("Zzz... I need a home", 8);
    else if (button == "Feed")
    {
        if (atHome()) llRegionSayTo((key)near(1), SG_CH, "SG1|FEED|" + llLinksetDataRead("sg.id"));
        else say("My bowl is too far away.", 8);
    }
    else if (button == "Clothes")
    {
        if (llList2String(gState, 2) == "jelly") llOwnerSay("I am asleep. Clothes come after the pop.");
        else clothesMenu();
    }
    else if (button == "Take off") net("WEAR|");
    else if (llListFindList(CLOTHES, [button]) >= 0) net("WEAR|" + llList2String(CLOTHES, llListFindList(CLOTHES, [button]) - 1));
    else if (button == "Cuddle")
    {
        frog("VOICE");
        say("♥", 4);
        frog("PLAY|happy");
    }
    else if (button == "Tag on" || button == "Tag off")
    {
        llLinksetDataWrite("sg.tag", llGetSubString(button, 4, -1));
        showText();
    }
    else if (button == "Refresh") net("CHECK");
    else if (button == "Send baby") net("SEND|" + llList2String(llParseString2List(llLinksetDataRead("sg.und"), ["|"], []), 0));
    else if (button == "Let go")
        menu("\nLet " + llList2String(gState, 0) + " go?\n\nHe hops away and never comes back, with all his clothes. This cannot be undone. Do you still have a boy and a girl?", ["Stay!", "Goodbye"]);
    else if (button == "Goodbye") net("FREE");
    else if (button == "Breed")
    {
        integer rest = (integer)llList2String(gState, 10) - llGetUnixTime();
        if (llList2String(gState, 2) != "adult") llOwnerSay("I am not grown up yet.");
        else if ((integer)llList2String(gState, 9) < 1) llOwnerSay("I had all my babies.");
        else if ((integer)llList2String(gState, 5) < 2) say("I am too shy. Be my friend first!", 10);
        else if (!atHome()) say("Not here. Take me to my home first.", 10);
        else if (rest > 0) llOwnerSay("I am resting. Next baby in " + hours(rest) + ".");
        else
        {
            llOwnerSay("Looking for a partner within 20 meters...");
            frog("SCAN");
        }
    }
    else if (button == "Yes" && gPartner != "")
    {
        net("BREED|" + gPartner);
        gPartner = "";
        frog("PLAY|happy");
    }
    else if ((integer)button > 0 && (integer)button * 2 <= llGetListLength(gPartners))
    {
        gPartner = llList2String(gPartners, (integer)button * 2 - 2);
        menu("\nA baby with " + llList2String(gPartners, (integer)button * 2 - 1) + "?\n\nBoth use up one baby (I have "
            + llList2String(gState, 9) + " left) and rest for some days. For each trait, each parent passes on one of its two versions, "
            + "50/50. Boy or girl is 50/50 too.", ["Yes", "No"]);
    }
}

// The server said no
refused(list words)
{
    string code = llList2String(words, 1);
    list say = ["RULESET_MISMATCH", "the rules have changed, I need an update", "SELF_PAIR", "a frog cannot pair with himself",
        "SAME_SEX", "it takes a boy and a girl", "FROZEN", "one of us needs help first", "NOT_OWNER", "both frogs must be yours",
        "IMMATURE", "one of us is not grown up", "ON_COOLDOWN", "one of us is still resting", "NO_BREEDS_LEFT", "one of us had all the babies"];
    if (code == "NOT_ELIGIBLE")
    {
        string why;
        integer i;
        for (i = 2; i < llGetListLength(words); ++i)
        {
            string reason = llList2String(words, i);
            integer at = llListFindList(say, [reason]);
            if (at >= 0) reason = llList2String(say, at + 1);
            if (why != "") why += "; ";
            why += reason;
        }
        llOwnerSay("No baby this time: " + why + ". Nothing was used up.");
        return;
    }
    if (code == "NOT_TAME")
    {
        string me = llLinksetDataRead("sg.id");
        string text = "The other one is too shy. Be friends first!";
        if (llListFindList(words, [me]) >= 0) text = "I am too shy. Be my friend first!";
        if (llGetListLength(words) > 3) text = "We are both too shy. Be our friend first!";
        say(text, 10);
        return;
    }
    say = ["PARTNER_NOT_PRESENT", "The other frog did not answer. Put both side by side and try again. Nothing was used up.",
        "OWNER_MISMATCH", "That frog belongs to someone else.", "UNKNOWN_ANIMAL", "The server does not know that frog.",
        "ALREADY_DELIVERED", "That baby already has a body.", "OBJECT_IN_USE", "There already is a frog in here. Please use a blank one.",
        "BIND_TOKEN_INVALID", "That token is used up or too old. Ask the operator again.", "NOT_IN_WARDROBE", "I do not have that.",
        "REQUEST_ID_REUSED", "That request was already used. Please start again."];
    integer at = llListFindList(say, [code]);
    if (at >= 0) llOwnerSay(llList2String(say, at + 1));
    else llOwnerSay("The server said no: " + code);
}

choosePartner(list found)
{
    gPartners = found;
    integer count = llGetListLength(found) / 2;
    if (count == 0)
    {
        llOwnerSay("I found no partner near me. It takes a boy and a girl, both grown up, both your friends, and each with a place in a home nearby.");
        return;
    }
    string text = "Who?";
    list buttons;
    integer i;
    for (i = 0; i < count; ++i)
    {
        text += "\n" + (string)(i + 1) + "  " + llGetSubString(llList2String(found, i * 2 + 1), 0, 30);
        buttons += (string)(i + 1);
    }
    menu(text, buttons);
}

default
{
    state_entry()
    {
        gFace = LINK_THIS;
        integer i;
        for (i = llGetNumberOfPrims(); i > 1; --i)
        {
            if (llGetLinkName(i) == "sg_eyes") gFace = i;
            else if (llGetLinkName(i) == "sg_leaf") gLeaf = i;
        }
        gBlank = "Blank Spriglet";
        if (llLinksetDataRead("sg.blank") != "") gBlank = "Waking up...";
        load();
        frog("TALK|0");
        showText();
    }

    on_rez(integer start) { llResetScript(); }

    changed(integer change)
    {
        if (change & CHANGED_OWNER) llResetScript();
    }

    touch_start(integer count)
    {
        integer i;
        for (i = 0; i < count; ++i)
        {
            if (llDetectedKey(i) != llGetOwner()) frog("PLAY|wave");
            else if (gDead) llOwnerSay("This copy is not alive any more. The real one lives in another object.");
            else if (gState == [] && llGetOwner() == llGetCreator() && llLinksetDataRead("sg.blank") == "")
            {
                openMenu();
                llTextBox(llGetOwner(), "\nOperator: enter the blank key of this build. Then take me back at once.", gMenuCh);
            }
            else if (gState == [])
            {
                llOwnerSay("Let me see if a frog is waiting for you... You can catch one at a frog spot, or make a baby.");
                net("CLAIM");
            }
            else mainMenu();
        }
    }

    listen(integer channel, string name, key id, string message)
    {
        if (gState == []) // the operator's text box
        {
            message = llStringTrim(message, STRING_TRIM);
            if (llStringLength(message) != 64) return;
            llLinksetDataWrite("sg.blank", message);
            gBlank = "Ready. Take me";
            showText();
            llOwnerSay("Stored. Take me into your inventory now. The next time I am put down, I claim a frog.");
        }
        else answer(message);
    }

    link_message(integer sender, integer number, string text, key id)
    {
        if (number != TO_FROG) return;
        list words = llParseStringKeepNulls(text, ["|"], []);
        string verb = llList2String(words, 0);
        if (verb == "STATE")
        {
            string before = llList2String(gState, 2);
            integer babies = (integer)llList2String(gState, 9);
            gHelp = "";
            load();
            if (before == "") hush(); // no longer "Waking up..."
            showText();
            if (before == "jelly" && llList2String(gState, 2) == "baby") talk("pop");
            else if (babies > 0 && (integer)llList2String(gState, 9) < 1) last();
            else sign();
        }
        else if (verb == "GIFT")
        {
            integer level = (integer)llList2String(gState, 5);
            load();
            gift(words, level);
        }
        else if (verb == "HOME") showText();
        else if (verb == "EMPTY") say("My bowl is empty. A jar, please!", 10);
        else if (verb == "WORE")
        {
            integer trust = (integer)llList2String(gState, 5);
            load();
            if (llList2String(words, 1) == "1")
            {
                if (friend(trust)) talk("friend");
                else talk("wear");
            }
        }
        else if (verb == "PARTNERS")
        {
            if (llList2String(words, 1) == "") choosePartner([]);
            else choosePartner(llList2List(words, 1, -1));
        }
        else if (verb == "BRED")
        {
            if (llList2String(gState, 9) == "1") last(); // the count is from before this baby
        }
        else if (verb == "BUBBLE")
        {
            gBubble = (integer)llList2String(words, 1);
            showText();
        }
        else if (verb == "SENT") llOwnerSay("Another bubble is on its way to your inventory.");
        else if (verb == "NO") refused(words);
        else if (verb == "FREED")
        {
            gDead = TRUE;
            gHelp = "Bye bye!";
            showText();
        }
        else if (verb == "BINDING" || verb == "BLANK" || verb == "WAITING")
        {
            gBlank = "Waking up...";
            if (verb != "BINDING") gBlank = "Nobody is waiting for you yet.\nCatch a frog or make a baby,\nthen touch me";
            showText();
        }
        else if (verb == "HELP")
        {
            string trouble = llGetSubString(text, 5, -1);
            if (trouble != gHelp) llOwnerSay(trouble + ". Please ask secondlife:///app/agent/" + (string)llGetCreator() + "/about for help.");
            gHelp = trouble;
            showText();
        }
        else if (verb == "DEAD")
        {
            gDead = TRUE;
            gHelp = "This copy is not alive any more";
            showText();
        }
    }

    timer()
    {
        integer now = llGetUnixTime();
        if (gSay != "" && now >= gSayEnds) hush();
        if (gListen && now >= gMenuEnds)
        {
            llListenRemove(gListen);
            gListen = 0;
            gLine = -1;
        }
        nextWake();
    }
}
