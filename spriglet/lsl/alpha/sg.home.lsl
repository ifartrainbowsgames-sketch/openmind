// Spriglet pre-alpha, sg.home: the mushroom house. Worm stick, two places for grown-up frogs, bowl, board and door. Root link.
// It never talks to the server. The frogs nearby do that, and tell the house what it needs.
// Contents: this script and one Spriglet worm stick. Links, both optional: sg_door (pivot at the hinge, built shut) and sg_bowl (face 1 some meals, face 2 full).

// ==== SETTINGS ====
list DOOR = [20.0, 95.0, 105.0, 110.0, 110.0]; // degrees open at trust level 0 to 4. Negate them if it opens inward
// Two places inside and two in front of the door: the floor under his feet, seen from the middle of the house root
// along its axes, then the way he looks as a turn in degrees. 0 is the root's
// forward, +X. From art/alpha/home/layout.json: door, window
list INSIDE = [<0.03821, 0.24399, -0.55095>, 5.0, <0.03821, -0.24601, -0.55095>, -5.0];
list OUTSIDE = [<0.98821, 0.33899, -0.60095>, 0.0, <1.04821, -0.36101, -0.60095>, 0.0];
integer STAY = 7;     // days after moving in before Make room can free his place, wherever he is by then
string STICK = "Spriglet worm stick";
integer HUNGRY = 50;                       // he gets a meal below this
integer ROOM = 200;                        // meals in the bowl, a guess
list FOOD = ["fruit_fly", "cricket", "worm", "moth"]; // the server knows no other meals
string FIRST = "cricket|20";                // what is in the bowl of a new home
// ==== END ====

integer SG_CH = -7340217;
integer FORGET = 300; // seconds without news before a frog is no longer on the board
integer BAN = 600;    // seconds before a frog who had to make room may come back
integer PAGE = 3;     // frogs on one page of the board

// Linkset data, so a reset or a take loses no food:
// home.food            code|meals|code|meals..., the oldest jar first
// home.id              this house. The object key changes when it is taken and put down again
// home.owner           another owner gets a house without frogs
// home.filled          who got the first meals. They come once, a reset, a take or a later owner brings no more
// home.p.<animal_id>   0 or 1, his place, then |time he moved in|name. He keeps it until Make room
// home.m.<animal_id>   meal_id|code|time|meal or food, of a meal that was offered. It leaves the bowl only when he says he ate it
// home.jars            the last jars that were emptied, in case TAKEN was lost
// home.door            the door when shut

// animal_id, time, then sg.state of the frog, see sg.net: 0 name, 1 sex, 2 stage, 5 trust level, 6 hunger, 7 sick,
// 9 babies left, 10 rests until, 11 grown up at, 14 gifts left
list gFrogs; // one text per frog, parts divided by |
list gOut;   // animal_id, until when he may not come back
string gHome; // home.id
integer gDoor;
integer gBowl;
rotation gShut;
integer gOpen = -2; // level the door shows, -1 for shut
integer gPage;
integer gMenuCh;
integer gListen;
integer gMenuEnds;

string part(integer frog, integer at) { return llList2String(llParseStringKeepNulls(llList2String(gFrogs, frog), ["|"], []), at); }

list places() { return llLinksetDataFindKeys("^home\\.p\\.", 0, 10); }

// The place of a frog, or -1. A grown-up without one gets a free one
integer placeFor(string animal, string name)
{
    string mine = llLinksetDataRead("home.p." + animal);
    if (mine != "") return (integer)llGetSubString(mine, 0, 0);
    integer at = llListFindList(gOut, [animal]);
    if (at >= 0 && llGetUnixTime() < llList2Integer(gOut, at + 1)) return -1;
    list taken;
    list names = places();
    integer i;
    for (i = 0; i < llGetListLength(names); ++i) taken += (integer)llGetSubString(llLinksetDataRead(llList2String(names, i)), 0, 0);
    for (i = 0; i < 2; ++i)
    {
        if (llListFindList(taken, [i]) < 0)
        {
            mine = llDumpList2String([i, llGetUnixTime(), name], "|");
            llLinksetDataWrite("home.p." + animal, mine);
            if (llLinksetDataRead("home.p." + animal) == mine) return i;
            return -1;
        }
    }
    return -1;
}

// Seconds until a place can be freed. The name is a key in linkset data
integer stays(string name)
{
    integer left = (integer)llList2String(llParseString2List(llLinksetDataRead(name), ["|"], []), 1) + STAY * 86400 - llGetUnixTime();
    if (left < 0) return 0;
    return left;
}

// He was let go, or lives in another house now. His place still stays taken for its days, or one house could serve new frogs every day.
// But two houses side by side both offer him one when he wakes up. If he took the other one, this one is free again at once
leave(string animal, integer offer)
{
    integer left = stays("home.p." + animal);
    if (left == 0 || left > STAY * 86400 - offer) llLinksetDataDelete("home.p." + animal);
}

// Where a place is in the region, as position|rotation
string spot(list where, integer place)
{
    rotation turn = llEuler2Rot(<0.0, 0.0, llList2Float(where, place * 2 + 1) * DEG_TO_RAD>) * llGetRot();
    return (string)(llGetPos() + llList2Vector(where, place * 2) * llGetRot()) + "|" + (string)turn;
}

integer meals()
{
    list food = llParseString2List(llLinksetDataRead("home.food"), ["|"], []);
    integer sum;
    integer i;
    for (i = 1; i < llGetListLength(food); i += 2) sum += llList2Integer(food, i);
    return sum;
}

showBowl()
{
    integer count = meals();
    string text = "Meals: " + (string)count;
    if (!count) text = "The bowl is empty.\nPut a jar next to me";
    integer link = gBowl;
    if (!link) link = LINK_THIS;
    list params = [PRIM_TEXT, text, <1.0, 1.0, 1.0>, 1.0];
    if (gBowl && llGetLinkNumberOfSides(gBowl) > 2)
        params += [PRIM_COLOR, 1, <1.0, 1.0, 1.0>, (float)(count > 0), PRIM_COLOR, 2, <1.0, 1.0, 1.0>, (float)(count * 2 > ROOM)];
    llSetLinkPrimitiveParamsFast(link, params);
}

// Puts meals in, or takes one out with -1. FALSE if it was not stored.
integer stock(string code, integer count)
{
    list food = llParseString2List(llLinksetDataRead("home.food"), ["|"], []);
    integer at = llListFindList(food, [code]);
    if (at < 0) food += [code, count];
    else food = llListReplaceList(food, [llList2Integer(food, at + 1) + count], at + 1, at + 1);
    at = llListFindList(food, [code]);
    if (llList2Integer(food, at + 1) < 1) food = llDeleteSubList(food, at, at + 1);
    string text = llDumpList2String(food, "|");
    if (text == "") llLinksetDataDelete("home.food");
    else llLinksetDataWrite("home.food", text);
    showBowl();
    return llLinksetDataRead("home.food") == text;
}

// The same meal keeps its meal_id until he answers, so a lost message never costs or gives a second one.
// FALSE if the bowl is empty.
integer feed(key frog, string animal, string kind)
{
    string name = "home.m." + animal;
    string meal = llLinksetDataRead(name);
    if (meal == "")
    {
        integer open = llGetListLength(llLinksetDataFindKeys("^home\\.m\\.", 0, 100));
        list food = llParseString2List(llLinksetDataRead("home.food"), ["|"], []);
        if (meals() - open < 1) return FALSE;
        // The first food that is not promised to somebody else
        integer i;
        for (i = 0; open >= llList2Integer(food, i + 1); i += 2) open -= llList2Integer(food, i + 1);
        meal = llDumpList2String([llGenerateKey(), llList2String(food, i), llGetUnixTime(), kind], "|");
        llLinksetDataWrite(name, meal);
        if (llLinksetDataRead(name) != meal) return FALSE;
    }
    list words = llParseString2List(meal, ["|"], []);
    llRegionSayTo(frog, SG_CH, "SG1|MEAL|" + llList2String(words, 1) + "|" + llList2String(words, 0) + "|" + llList2String(words, 3));
    return TRUE;
}

// ATE uses the meal up, KEEP gives it back
answered(string id, integer ate)
{
    list names = llLinksetDataFindKeys("^home\\.m\\.", 0, 100);
    integer i;
    for (i = 0; i < llGetListLength(names); ++i)
    {
        list words = llParseString2List(llLinksetDataRead(llList2String(names, i)), ["|"], []);
        if (llList2String(words, 0) == id)
        {
            llLinksetDataDelete(llList2String(names, i));
            if (ate) stock(llList2String(words, 1), -1);
            return;
        }
    }
}

// The door follows the frog of this house who trusts most.
setDoor()
{
    integer best = -1;
    integer now = llGetUnixTime();
    integer i;
    for (i = llGetListLength(gFrogs) - 1; i >= 0; --i)
    {
        if (now - (integer)part(i, 1) > FORGET) gFrogs = llDeleteSubList(gFrogs, i, i);
        else if ((integer)part(i, 7) > best && llLinksetDataRead("home.p." + part(i, 0)) != "") best = (integer)part(i, 7);
    }
    if (best == gOpen || best > 4) return;
    gOpen = best;
    if (!gDoor) return;
    float angle;
    if (best >= 0) angle = llList2Float(DOOR, best);
    llSetLinkPrimitiveParamsFast(gDoor, [PRIM_ROT_LOCAL, gShut * llEuler2Rot(<0.0, 0.0, angle * DEG_TO_RAD>)]);
}

string hours(integer seconds)
{
    if (seconds > 172800) return (string)(seconds / 86400 + 1) + " days";
    return (string)(seconds / 3600 + 1) + " hours";
}

string row(integer frog)
{
    integer now = llGetUnixTime();
    integer left = (integer)part(frog, 11);
    integer rest = (integer)part(frog, 12) - now;
    integer grow = (integer)part(frog, 13) - now;
    string text = "\n" + llGetSubString(part(frog, 2), 0, 20) + ": tummy " + part(frog, 8) + ", "
        + llList2String(["shy", "curious", "friend", "best friend", "family"], (integer)part(frog, 7)) + ", gifts " + part(frog, 16);
    if (part(frog, 9) == "1") text += ", SICK";
    if (part(frog, 4) != "adult" && grow > 0) return text + ", grown up in " + hours(grow);
    if (part(frog, 4) != "adult") return text;
    if (llLinksetDataRead("home.p." + part(frog, 0)) == "") return text + ", asleep, needs a home";
    if (left < 1) return text + ", had all babies";
    if (rest > 0) return text + ", baby in " + hours(rest);
    if ((integer)part(frog, 7) < 2) return text + ", no baby before he is a friend";
    return text + ", can have a baby";
}

openMenu(string text, list buttons)
{
    if (!gListen)
    {
        gMenuCh = -10000 - (integer)llFrand(2000000000.0);
        gListen = llListen(gMenuCh, "", llGetOwner(), "");
    }
    gMenuEnds = llGetUnixTime() + 90;
    llDialog(llGetOwner(), text, buttons, gMenuCh);
}

board()
{
    integer count = llGetListLength(gFrogs);
    if (gPage * PAGE >= count) gPage = 0;
    string text = "\nPlaces taken: " + (string)llGetListLength(places()) + " of 2. Meals in the bowl: " + (string)meals();
    list names = places();
    integer i;
    for (i = 0; i < llGetListLength(names); ++i)
    {
        string name = llList2String(names, i);
        text += "\n" + llGetSubString(llList2String(llParseStringKeepNulls(llLinksetDataRead(name), ["|"], []), 2), 0, 20) + ": ";
        if (stays(name)) text += "place kept " + (string)((stays(name) + 86399) / 86400) + " more days";
        else text += "can make room";
    }
    if (!count) text += "\nNo frog of yours is within 20 meters.";
    for (i = gPage * PAGE; i < count && i < (gPage + 1) * PAGE; ++i) text += row(i);
    list buttons = ["OK", "Worm stick"];
    if (names != []) buttons += "Make room";
    if (count > PAGE) buttons += "Next";
    openMenu(text, buttons);
}

makeRoom()
{
    string text = "\nWho moves out? A place can be freed " + (string)STAY + " days after he moved in. He falls asleep until he finds another home, and can come back after 10 minutes if a place is free.\n";
    list buttons = ["Back"];
    list names = places();
    integer i;
    for (i = 0; i < llGetListLength(names); ++i)
    {
        string name = llList2String(names, i);
        list mine = llParseStringKeepNulls(llLinksetDataRead(name), ["|"], []);
        string number = (string)(llList2Integer(mine, 0) + 1);
        text += "\n" + number + "  " + llGetSubString(llList2String(mine, 2), 0, 30);
        if (stays(name)) text += ": in " + (string)((stays(name) + 86399) / 86400) + " days";
        else buttons += "Free " + number;
    }
    openMenu(text, buttons);
}

free(string place)
{
    list names = places();
    integer i;
    for (i = 0; i < llGetListLength(names); ++i)
    {
        string name = llList2String(names, i);
        if ((integer)llGetSubString(llLinksetDataRead(name), 0, 0) == (integer)place - 1 && stays(name) == 0)
        {
            llLinksetDataDelete(name);
            gOut = llList2List([llGetSubString(name, 7, -1), llGetUnixTime() + BAN] + gOut, 0, 9);
        }
    }
    setDoor();
    llSay(SG_CH, "SG1|HOME?|" + gHome); // he answers and hears that his place is gone
}

giveStick()
{
    if (llGetInventoryType(STICK) == INVENTORY_OBJECT)
    {
        llGiveInventory(llGetOwner(), STICK);
        llOwnerSay("Your worm stick is in your inventory. Wear it and touch a frog spot.");
    }
    else llOwnerSay("My worm stick is missing. Please tell the maker of this house.");
}

default
{
    state_entry()
    {
        integer i;
        if (llLinksetDataRead("home.owner") != (string)llGetOwner())
        {
            list old = places() + llLinksetDataFindKeys("^home\\.m\\.", 0, 100);
            for (i = 0; i < llGetListLength(old); ++i) llLinksetDataDelete(llList2String(old, i));
            llLinksetDataDelete("home.id");
            llLinksetDataWrite("home.owner", (string)llGetOwner());
        }
        // The maker's own house may have been fed and tried out, so whoever gets it from the maker starts fresh
        string filled = llLinksetDataRead("home.filled");
        if (filled == "" || (filled == (string)llGetCreator() && llGetOwner() != llGetCreator()))
        {
            llLinksetDataDelete("home.jars");
            llLinksetDataWrite("home.food", FIRST);
            if (llLinksetDataRead("home.food") == FIRST) llLinksetDataWrite("home.filled", (string)llGetOwner());
        }
        if (llLinksetDataRead("home.id") == "") llLinksetDataWrite("home.id", (string)llGenerateKey());
        gHome = llLinksetDataRead("home.id");
        for (i = llGetNumberOfPrims(); i > 1; --i)
        {
            if (llGetLinkName(i) == "sg_door") gDoor = i;
            else if (llGetLinkName(i) == "sg_bowl") gBowl = i;
        }
        if (gDoor)
        {
            // Build it shut. The first run remembers that
            if (llLinksetDataRead("home.door") == "")
                llLinksetDataWrite("home.door", (string)llList2Rot(llGetLinkPrimitiveParams(gDoor, [PRIM_ROT_LOCAL]), 0));
            gShut = (rotation)llLinksetDataRead("home.door");
        }
        showBowl();
        setDoor();
        llListen(SG_CH, "", NULL_KEY, "");
        llSetTimerEvent(2.0);
    }

    on_rez(integer start) { llResetScript(); }

    changed(integer change)
    {
        if (change & (CHANGED_OWNER | CHANGED_LINK)) llResetScript();
    }

    touch_start(integer count)
    {
        integer i;
        for (i = 0; i < count; ++i)
        {
            if (llDetectedKey(i) == llGetOwner())
            {
                gPage = 0;
                board();
            }
        }
    }

    listen(integer channel, string name, key id, string message)
    {
        if (channel == gMenuCh && channel != 0)
        {
            if (message == "Next")
            {
                ++gPage;
                board();
            }
            else if (message == "Back") board();
            else if (message == "Worm stick") giveStick();
            else if (message == "Make room") makeRoom();
            else if (llGetSubString(message, 0, 4) == "Free ") free(llGetSubString(message, 5, -1));
            return;
        }
        list words = llParseStringKeepNulls(message, ["|"], []);
        string verb = llList2String(words, 1);
        list details = llGetObjectDetails(id, [OBJECT_OWNER, OBJECT_CREATOR]);
        if (llList2String(words, 0) != "SG1" || llList2Key(details, 0) != llGetOwner() || llList2Key(details, 1) != llGetCreator()) return;

        if (verb == "FROG" && llGetListLength(words) == 20)
        {
            string animal = llList2String(words, 2);
            integer i;
            for (i = llGetListLength(gFrogs) - 1; i >= 0; --i)
                if (part(i, 0) == animal) gFrogs = llDeleteSubList(gFrogs, i, i);
            integer grown = llList2String(words, 6) == "adult";
            integer place = -1;
            if (grown)
            {
                string his = llList2String(words, 3);
                if (his != "" && his != gHome) // he lives in another house now
                {
                    leave(animal, 300);
                    setDoor();
                    return;
                }
                place = placeFor(animal, llList2String(words, 4));
                if (place < 0) llRegionSayTo(id, SG_CH, "SG1|FULL|" + gHome);
                else llRegionSayTo(id, SG_CH, "SG1|PLACE|" + gHome + "|" + spot(INSIDE, place) + "|" + spot(OUTSIDE, place));
            }
            if (llGetListLength(gFrogs) < 30) gFrogs += animal + "|" + (string)llGetUnixTime() + "|" + llDumpList2String(llList2List(words, 4, -1), "|");
            setDoor();
            // An old offer is repeated until he answers, even if he looks full by now
            if (llList2String(words, 6) != "jelly" && (place >= 0 || !grown)
                && ((integer)llList2String(words, 10) < HUNGRY || llLinksetDataRead("home.m." + animal) != "")) feed(id, animal, "meal");
        }
        else if (verb == "FEED") // by hand
        {
            if (!feed(id, llList2String(words, 2), "food")) llRegionSayTo(id, SG_CH, "SG1|EMPTY");
        }
        else if (verb == "PLACE?") llRegionSayTo(id, SG_CH, "SG1|HOME?|" + gHome);
        else if (verb == "GONE") // he was let go
        {
            leave(llList2String(words, 2), 0);
            setDoor();
        }
        else if (verb == "ATE") answered(llList2String(words, 2), TRUE);
        else if (verb == "KEEP") answered(llList2String(words, 2), FALSE);
        else if (verb == "BOWL?") llRegionSayTo(id, SG_CH, "SG1|BOWL");
        else if (verb == "JAR")
        {
            string code = llList2String(words, 2);
            integer count = (integer)llList2String(words, 3);
            string done = llLinksetDataRead("home.jars");
            if (llSubStringIndex(done, (string)id) < 0)
            {
                if (count < 1 || llListFindList(FOOD, [code]) < 0 || meals() + count > ROOM)
                {
                    llRegionSayTo(id, SG_CH, "SG1|KEEP|" + code);
                    return;
                }
                if (!stock(code, count)) return;
                llLinksetDataWrite("home.jars", llDumpList2String(llList2List((string)id + llParseString2List(done, ["|"], []), 0, 9), "|"));
            }
            llRegionSayTo(id, SG_CH, "SG1|TAKEN|" + code);
        }
    }

    timer()
    {
        integer now = llGetUnixTime();
        if (gListen && now >= gMenuEnds)
        {
            llListenRemove(gListen);
            gListen = 0;
        }
        // Offers to frogs who left a week ago go back into the bowl
        list names = llLinksetDataFindKeys("^home\\.m\\.", 0, 100);
        integer i;
        for (i = 0; i < llGetListLength(names); ++i)
            if (now - (integer)llList2String(llParseString2List(llLinksetDataRead(llList2String(names, i)), ["|"], []), 2) > 604800)
                llLinksetDataDelete(llList2String(names, i));
        setDoor();
        llSay(SG_CH, "SG1|HOME?|" + gHome); // heard within 20 meters
        llSetTimerEvent(60.0);
    }
}
