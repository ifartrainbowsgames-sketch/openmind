// Spriglet pre-alpha, sg.catch: the frog spot. A worm on a cord hangs in the grass. When two eyes peek out and the cord pulls,
// a tap in time catches a frog, a bug or a coin. Root link.
// There is no money event here and there never may be. The player needs the worm stick that comes with a home,
// but nothing for sale changes what bites or how often.
// This script judges the timing and the age of the account. The server judges the limits and draws the catch.
// Contents: this script, one blank frog, and one object for each bug, named Spriglet fruit fly, Spriglet cricket, Spriglet worm, Spriglet moth.
// Links, all optional and built where they belong in the grass: sg_spot_eyes, sg_spot_worm, sg_spot_coin.

string SERVER = "https://example.invalid"; // no slash at the end. The only place to change it
string CROAK = "";                         // sound asset, silent while empty

// ==== GAME, all guesses ====
float UP_FOR = 1.6;     // seconds the eyes stay up
float GRACE = 0.4;      // extra time for a slow connection
float WAIT_MIN = 2.0;   // seconds before a croak or the eyes
float WAIT_MORE = 3.0;
integer CROAKS = 2;     // at most, before the eyes come
integer TRIES = 3;      // then somebody else may have a turn. Touching the grass starts a new one
integer TIMEOUT = 60;   // seconds before a silent player loses the turn
float SPREAD = 0.12;    // how far from their place the eyes may come up, as part of the spot's size. More leaves the grass
string STICK = "Spriglet worm stick"; // worn in the hand. The home gives it out
integer MIN_AGE = 30;   // days an account must be old to catch frogs. Bugs and coins are for everyone
// ==== END ====

integer SG_CH = -7340217;
vector WHITE = <1.0, 1.0, 1.0>;

list BUGS = ["fruit_fly", "a fruit fly", "cricket", "a cricket", "worm", "a worm", "moth", "a moth, his favourite"];

// Linkset data: spot.id, spot.key, spot.token until the bind answered, and
// spot.c.<avatar> = request_id|1 or 0 for frogs, of a catch the server has not answered

string gId;
integer gHalt;
integer gGroup;
string gBlank;

// What the game is doing
integer FREE = 0;
integer ASKING = 1;   // the worm flies in, quota and age are on their way
integer HIDDEN = 2;
integer UP = 3;
integer LATE = 4;     // eyes are down, a late tap still counts
integer LANDING = 5;  // catch request
integer SHOWING = 6;  // the catch hangs on the cord for a moment
integer gGame;
key gPlayer;
key gStick;
integer gTurnEnds;
integer gTries;
integer gCroaks;
integer gFly;  // steps the worm still has to fall
integer gFrogs; // frogs may bite
integer gAge;  // of the account in days, -1 until it is known
key gAgeReq;
string gQuota; // the reply, until the age is there too

list gQueue; // path, extra fields as name|value|..., avatar. The first entry is the one in flight
key gReq;
integer gSentAt;
integer gRetryAt;
integer gWait;
integer gSkew;
integer gSkewed;

integer gEyes;
vector gEyesAt;
integer gWorm;
vector gWormAt;
integer gCoin;
integer gMenuCh;
integer gListen;

tell(key who, string text) { llRegionSayTo(who, 0, text); }

// What an object is called in here and in the player's inventory: "Spriglet ducky hat" for ducky_hat
string named(string code) { return "Spriglet " + llDumpList2String(llParseString2List(code, ["_"], []), " "); }

// A JSON value, or "" if it is missing or null
string field(string body, string name)
{
    string value = llJsonGetValue(body, [name]);
    if (value == JSON_INVALID || value == JSON_NULL) return "";
    if (value == JSON_TRUE) return "1";
    if (value == JSON_FALSE) return "0";
    return value;
}

sign()
{
    string text = "Frog spot\nWear your worm stick and touch the grass";
    if (gHalt) text = "This frog spot is closed";
    else if (gId == "") text = "This frog spot is not open yet";
    else if (gBlank == "") text = "All frogs are asleep";
    else if (gGame != FREE) text = llGetDisplayName(gPlayer) + " holds the worm";
    llSetText(text, WHITE, 1.0);
}

vector around()
{
    vector size = llGetScale();
    float angle = llFrand(TWO_PI);
    float far = llFrand(SPREAD);
    return <llCos(angle) * far * size.x, llSin(angle) * far * size.y, 0.0>;
}

showEyes(integer up)
{
    if (!gEyes)
    {
        if (up) llSetText("( o )( o )", <0.6, 1.0, 0.5>, 1.0);
        else sign();
    }
    else llSetLinkPrimitiveParamsFast(gEyes, [PRIM_COLOR, ALL_SIDES, WHITE, (float)up, PRIM_POS_LOCAL, gEyesAt + around() * up]);
}

// The worm at its place, or this much above it. The cord follows it by itself
showWorm(integer visible, float above)
{
    if (gWorm) llSetLinkPrimitiveParamsFast(gWorm, [PRIM_COLOR, ALL_SIDES, WHITE, (float)visible, PRIM_POS_LOCAL, gWormAt + <0.0, 0.0, above>]);
}

showCoin(integer visible)
{
    if (gCoin) llSetLinkPrimitiveParamsFast(gCoin, [PRIM_COLOR, ALL_SIDES, WHITE, (float)visible]);
}

endTurn()
{
    if (gStick != NULL_KEY) llRegionSayTo(gStick, SG_CH, "SG1|CORD|");
    gGame = FREE;
    gPlayer = gStick = gAgeReq = NULL_KEY;
    gQuota = "";
    gFly = 0;
    showWorm(FALSE, 0.0);
    showCoin(FALSE);
    showEyes(FALSE);
    sign();
}

// ---- Server

add(string path, string extra, key avatar) { gQueue += [path, extra, avatar]; }

// Groups cannot own a Spriglet or a frog spot (D-010), and the server cannot see it
integer groupOwned()
{
    if (llList2Key(llGetObjectDetails(llGetKey(), [OBJECT_OWNER]), 0) != NULL_KEY)
    {
        gGroup = FALSE;
        return FALSE;
    }
    if (!gGroup) llSay(0, "A group cannot own a frog spot.");
    gGroup = TRUE;
    return TRUE;
}

addCatch(key avatar)
{
    integer i;
    for (i = 0; i < llGetListLength(gQueue); i += 3)
        if (llList2String(gQueue, i) == "/v1/spot/catch" && llList2Key(gQueue, i + 2) == avatar) return;
    list open = llParseString2List(llLinksetDataRead("spot.c." + (string)avatar), ["|"], []);
    string frogs = JSON_FALSE;
    if (llList2String(open, 1) == "1") frogs = JSON_TRUE;
    add("/v1/spot/catch", "avatar_id|" + (string)avatar + "|request_id|" + llList2String(open, 0) + "|frogs|" + frogs, avatar);
}

// No answer. A catch is repeated with the same request_id until the server answers. Players can ask again for the rest.
failed()
{
    gReq = NULL_KEY;
    gWait *= 2;
    if (gWait < 30) gWait = 30;
    if (gWait > 1800) gWait = 1800;
    gRetryAt = llGetUnixTime() + gWait;

    string path = llList2String(gQueue, 0);
    key avatar = llList2Key(gQueue, 2);
    if (path == "/v1/spot/catch" && gGame == LANDING && gPlayer == avatar)
    {
        tell(avatar, "You caught something! The frog spot needs a moment, then you get it by itself.");
        endTurn();
    }
    else if (path == "/v1/spot/quota")
    {
        gQueue = llDeleteSubList(gQueue, 0, 2);
        tell(avatar, "The frog spot is dreaming. Please try again in a few minutes.");
        if (gPlayer == avatar) endTurn();
    }
}

send()
{
    string path = llList2String(gQueue, 0);
    integer open = path == "/v1/spot/bind"; // the only request without a signature
    list fields;
    if (!open) fields = ["spot_id", gId];
    fields += ["region", llGetRegionName()];
    if (!open) fields += ["sent_at", llGetUnixTime() + gSkew];
    if (llList2String(gQueue, 1) != "") fields += llParseStringKeepNulls(llList2String(gQueue, 1), ["|"], []);
    string body = llList2Json(JSON_OBJECT, fields);

    list options = [HTTP_METHOD, "POST", HTTP_MIMETYPE, "application/json;charset=utf-8", HTTP_ACCEPT, "application/json",
        HTTP_VERBOSE_THROTTLE, FALSE];
    if (!open) options += [HTTP_CUSTOM_HEADER, "X-Spriglet-Signature", llHMAC(llLinksetDataRead("spot.key"),
        "SPRIGLET1\n" + path + "\n" + (string)llGetKey() + "\n" + (string)llGetOwner() + "\n" + body, "sha256")];
    gSentAt = llGetUnixTime();
    gReq = llHTTPRequest(SERVER + path, options, body);
    if (gReq == NULL_KEY) failed(); // throttled
}

// One request at a time and at most one a second stays well under 25 in 20 seconds.
// While something may bite the game owns the timer.
pump()
{
    integer now = llGetUnixTime();
    if (gReq == NULL_KEY && gQueue != [] && !gHalt && now >= gRetryAt && now != gSentAt)
    {
        if (groupOwned()) gRetryAt = now + 300;
        else send();
    }
    if ((gGame >= HIDDEN && gGame <= LATE) || gGame == SHOWING) return;
    float wait;
    if (gQueue != [] && !gHalt)
    {
        wait = (float)(gRetryAt - now);
        if (gReq != NULL_KEY) wait = (float)(gSentAt + 90 - now);
        if (wait < 1.5) wait = 1.5;
    }
    if (gGame != FREE && (wait == 0.0 || wait > 5.0)) wait = 5.0; // to notice a player who left
    if (gFly) wait = 0.2;
    llSetTimerEvent(wait);
}

// ---- The game

string until(string time)
{
    integer left = (integer)time - llGetUnixTime() - gSkew;
    if (left > 172800) return (string)(left / 86400 + 1) + " days";
    if (left < 0) left = 0;
    return (string)(left / 3600 + 1) + " hours";
}

// Days since 1970 of a date like 2026-12-24
integer day(string date)
{
    integer year = (integer)llGetSubString(date, 0, 3);
    integer month = (integer)llGetSubString(date, 5, 6);
    if (month < 3)
    {
        --year;
        month += 12;
    }
    return 365 * year + year / 4 - year / 100 + year / 400 + (153 * month - 457) / 5 + (integer)llGetSubString(date, 8, 9) - 719469;
}

// The stick in the hand. It has the same maker as this spot, so a box with the right name does not do
key stickOf(key who)
{
    list worn = llGetAttachedList(who);
    integer i;
    for (i = 0; i < llGetListLength(worn); ++i)
    {
        list details = llGetObjectDetails(llList2Key(worn, i), [OBJECT_NAME, OBJECT_CREATOR]);
        if (llList2String(details, 0) == STICK && llList2Key(details, 1) == llGetCreator()) return llList2Key(worn, i);
    }
    return NULL_KEY;
}

begin(key who, key stick)
{
    gPlayer = who;
    gStick = stick;
    gGame = ASKING;
    gTurnEnds = llGetUnixTime() + TIMEOUT;
    gTries = TRIES;
    gAge = -1;
    gQuota = "";
    gAgeReq = llRequestAgentData(who, DATA_BORN);
    add("/v1/spot/quota", "avatar_id|" + (string)who, who);
    sign();
    gFly = 4;
    showWorm(TRUE, 1.0);
    integer link = gWorm;
    if (!link) link = llGetLinkNumber();
    llRegionSayTo(stick, SG_CH, "SG1|CORD|" + (string)llGetLinkKey(link));
}

wait() { llSetTimerEvent(WAIT_MIN + llFrand(WAIT_MORE)); }

hide()
{
    gGame = HIDDEN;
    gCroaks = (integer)llFrand((float)CROAKS + 1.0);
    showEyes(FALSE);
    showWorm(TRUE, 0.0);
    wait();
}

// Quota and age are both there
start()
{
    if (gGame != ASKING || gQuota == "" || gAge < 0) return;
    integer waiting = (integer)field(gQuota, "pending");
    integer frogs = (integer)field(gQuota, "frogs_left");
    integer small = (integer)field(gQuota, "bugs_left") + (integer)field(gQuota, "coins_left");
    gFrogs = gAge >= MIN_AGE;
    string back = until(field(gQuota, "resets_at"));
    gQuota = "";
    if (small < 1 && (!gFrogs || frogs < 1 || waiting > 1))
    {
        string text = "Nothing bites for you any more today. Come back in " + back + ".";
        if (gFrogs && frogs > 0) text = "Wake up your frogs first! Two are waiting in your inventory. Put them down near your home. Lost them? Touch the frog post.";
        tell(gPlayer, text);
        endTurn();
        return;
    }
    if (!gFrogs) tell(gPlayer, "Frogs trust avatars from " + (string)MIN_AGE + " days on, and yours is " + (string)gAge + " days old. Bugs and coins bite already.");
    tell(gPlayer, "Shhh. Watch the worm, and tap when something pulls!");
    gFly = 0;
    hide();
}

miss(string why)
{
    --gTries;
    if (gTries > 0)
    {
        tell(gPlayer, why + " Nothing is lost, he comes back...");
        gTurnEnds = llGetUnixTime() + TIMEOUT;
        hide();
    }
    else
    {
        tell(gPlayer, why + " Nothing is lost. Touch the grass to try again!");
        endTurn();
        pump();
    }
}

caught()
{
    string name = "spot.c." + (string)gPlayer;
    string value = (string)llGenerateKey() + "|" + (string)gFrogs;
    llLinksetDataWrite(name, value);
    if (llLinksetDataRead(name) != value) // never send what we cannot repeat
    {
        tell(gPlayer, "The frog spot is full of notes and cannot write down your catch. Please tell its owner.");
        endTurn();
        return;
    }
    gGame = LANDING;
    gTurnEnds = llGetUnixTime() + TIMEOUT;
    tell(gPlayer, "Got it!");
    addCatch(gPlayer);
}

landed(string body, key avatar)
{
    llLinksetDataDelete("spot.c." + (string)avatar); // first, so that it is handed over only once
    string got = field(body, "got");
    if (gPlayer == avatar && gGame == LANDING)
    {
        // It flies out on the cord
        gGame = SHOWING;
        showEyes(FALSE);
        showWorm(TRUE, 0.6);
        showCoin(got == "coin");
        llSetTimerEvent(3.0);
    }
    string left = " Left for you: " + field(body, "bugs_left") + " bugs and " + field(body, "coins_left") + " coins today, "
        + field(body, "frogs_left") + " frogs this week.";
    if (got == "coin")
    {
        tell(avatar, "A frog coin! You have " + field(body, "coins") + ". Spend them at the Coin shop or the claw machine." + left);
        return;
    }
    if (got == "bug")
    {
        string code = field(body, "item_code");
        integer at = llListFindList(BUGS, [code]);
        string name = code;
        if (at >= 0) name = llList2String(BUGS, at + 1);
        if (llGetInventoryType(named(code)) != INVENTORY_OBJECT)
        {
            llOwnerSay("I have no object named " + named(code) + ". secondlife:///app/agent/" + (string)avatar + "/about should have got one.");
            tell(avatar, "You caught " + name + ", but I ran out of them. I told my owner.");
            return;
        }
        tell(avatar, "You caught " + name + "! It is in your inventory. Put it down near your frog." + left);
        llGiveInventory(avatar, named(code));
        return;
    }
    string child = "a boy";
    if (field(body, "sex") == "f") child = "a girl";
    string text = "He does not let go of the worm! You caught " + field(body, "name") + ", " + child;
    if (field(body, "stage") == "jelly") text += ", asleep in a bubble";
    tell(avatar, text + ". Put the frog from your inventory down near your home, and " + field(body, "name") + " wakes up." + left);
    llGiveInventory(avatar, gBlank);
}

opened(string body)
{
    string id = field(body, "spot_id");
    string secret = field(body, "spot_key");
    llLinksetDataWrite("spot.key", secret);
    llLinksetDataWrite("spot.id", id);
    if (id == "" || secret == "" || llLinksetDataRead("spot.key") != secret || llLinksetDataRead("spot.id") != id)
    {
        llLinksetDataDelete("spot.id");
        llOwnerSay("I could not store my identity. Ask for a new token.");
        return;
    }
    llLinksetDataDelete("spot.token");
    gId = id;
    llOwnerSay("Connected.");
    sign();
}

refused(string path, string extra, key avatar, string body, string code)
{
    if (code == "CLOCK_SKEW" && !gSkewed)
    {
        gSkewed = TRUE;
        gSkew = (integer)field(body, "server_time") - llGetUnixTime();
        gQueue = [path, extra, avatar] + gQueue;
        return;
    }
    if (path == "/v1/spot/catch") llLinksetDataDelete("spot.c." + (string)avatar);
    else if (path == "/v1/spot/bind") llLinksetDataDelete("spot.token");

    if (code == "CATCH_LIMIT" && (integer)field(body, "frogs_left") > 0 && (integer)field(body, "pending") > 1) tell(avatar, "It got away. Wake up your frogs first!");
    else if (code == "CATCH_LIMIT") tell(avatar, "It got away. Nothing bites for you any more today. Come back in " + until(field(body, "resets_at")) + ".");
    else
    {
        if (code == "SPOT_INACTIVE" || code == "UNAUTHENTICATED" || code == "WRONG_GRID" || code == "OWNER_MISMATCH") gHalt = TRUE;
        llOwnerSay("The server refused " + path + ": " + code + " " + field(body, "field"));
        if (avatar != NULL_KEY) tell(avatar, "The frog spot has a problem and told its owner.");
    }
    if (gPlayer == avatar) endTurn();
    sign();
}

vector built(string name, integer link)
{
    if (llLinksetDataRead(name) == "") llLinksetDataWrite(name, (string)llList2Vector(llGetLinkPrimitiveParams(link, [PRIM_POS_LOCAL]), 0));
    return (vector)llLinksetDataRead(name);
}

setup()
{
    gBlank = "";
    list bugs;
    integer i;
    for (i = 0; i < llGetListLength(BUGS); i += 2)
    {
        string bug = named(llList2String(BUGS, i));
        bugs += bug;
        if (llGetInventoryType(bug) != INVENTORY_OBJECT) llOwnerSay("Missing bug: " + bug);
    }
    for (i = llGetInventoryNumber(INVENTORY_OBJECT) - 1; i >= 0; --i)
    {
        string name = llGetInventoryName(INVENTORY_OBJECT, i);
        if (llListFindList(bugs, [name]) < 0) gBlank = name;
        if (!(llGetInventoryPermMask(name, MASK_OWNER) & PERM_COPY)) llOwnerSay("I need a \"" + name + "\" that you can copy.");
    }
    if (gBlank == "") llOwnerSay("Put one blank frog into me.");
    else if (llGetInventoryPermMask(gBlank, MASK_NEXT) & (PERM_COPY | PERM_MODIFY))
    {
        llOwnerSay("Stop: the next owner of \"" + gBlank + "\" may copy or modify it. Turn both off, then I open.");
        gBlank = "";
    }
}

default
{
    state_entry()
    {
        gReq = gPlayer = gStick = gAgeReq = NULL_KEY;
        gId = llLinksetDataRead("spot.id");
        integer i;
        for (i = llGetNumberOfPrims(); i > 1; --i)
        {
            if (llGetLinkName(i) == "sg_spot_eyes") gEyes = i;
            else if (llGetLinkName(i) == "sg_spot_worm") gWorm = i;
            else if (llGetLinkName(i) == "sg_spot_coin") gCoin = i;
        }
        // Where they were built. A reset in the middle of a turn must not make another place of it
        if (gEyes) gEyesAt = built("spot.eyes", gEyes);
        if (gWorm) gWormAt = built("spot.worm", gWorm);
        if (llSubStringIndex(SERVER, "example.invalid") >= 0)
        {
            gHalt = TRUE;
            llOwnerSay("The server address is not set, so the frog spot stays closed.");
        }
        setup();

        // Catches from before the reset that never got an answer
        list open = llLinksetDataFindKeys("^spot\\.c\\.", 0, 20);
        for (i = 0; i < llGetListLength(open) && gId != ""; ++i)
            addCatch((key)llGetSubString(llList2String(open, i), 7, -1));
        string token = llLinksetDataRead("spot.token");
        if (token != "" && gId == "") add("/v1/spot/bind", "bind_token|" + token, NULL_KEY);

        endTurn();
        pump();
    }

    on_rez(integer start) { llResetScript(); }

    changed(integer change)
    {
        if (change & (CHANGED_OWNER | CHANGED_LINK)) llResetScript();
        if (change & CHANGED_INVENTORY)
        {
            setup();
            sign();
        }
    }

    touch_start(integer count)
    {
        integer i;
        for (i = 0; i < count; ++i)
        {
            key who = llDetectedKey(i);
            if (gId == "" && who == llGetOwner() && !gHalt)
            {
                if (gListen) llListenRemove(gListen);
                gMenuCh = -10000 - (integer)llFrand(2000000000.0);
                gListen = llListen(gMenuCh, "", who, "");
                llTextBox(who, "\nPaste the bind token of this frog spot.", gMenuCh);
            }
            else if (gId == "" || gHalt || gBlank == "") tell(who, "The frog spot is closed right now.");
            else if (gGame == FREE)
            {
                key stick = stickOf(who);
                if (llLinksetDataRead("spot.c." + (string)who) != "") tell(who, "Your last catch is still on its way to you.");
                else if (gRetryAt > llGetUnixTime()) tell(who, "The frog spot is dreaming. Please try again in a few minutes.");
                else if (stick == NULL_KEY) tell(who, "You need a worm stick. It comes with your free home from the Coin shop.");
                else begin(who, stick);
                pump();
            }
            else if (who != gPlayer) tell(who, "Somebody else holds the worm. It is your turn in a moment.");
            else if (gGame == UP || gGame == LATE)
            {
                caught();
                pump();
            }
            else if (gGame == HIDDEN) miss("Too early! He hides.");
        }
    }

    listen(integer channel, string name, key id, string message)
    {
        // The operator's text box
        llListenRemove(gListen);
        gListen = 0;
        string token = llStringTrim(message, STRING_TRIM);
        if (gId != "" || token == "" || llSubStringIndex(token, "|") >= 0 || gQueue != []) return;
        llLinksetDataWrite("spot.token", token);
        add("/v1/spot/bind", "bind_token|" + token, NULL_KEY);
        pump();
    }

    dataserver(key request, string data)
    {
        if (request != gAgeReq) return;
        gAgeReq = NULL_KEY;
        gAge = day(llGetDate()) - day(data);
        if (gAge < 0) gAge = 0;
        start();
    }

    http_response(key id, integer status, list meta, string body)
    {
        if (id != gReq) return;
        gReq = NULL_KEY;
        string code = field(body, "code");
        integer good = field(body, "ok") == "1";
        if (status == 499 || status >= 500 || (!good && code == "")) failed();
        else
        {
            string path = llList2String(gQueue, 0);
            string extra = llList2String(gQueue, 1);
            key avatar = llList2Key(gQueue, 2);
            gQueue = llDeleteSubList(gQueue, 0, 2);
            gWait = 0;
            gRetryAt = 0;
            if (!good) refused(path, extra, avatar, body, code);
            else
            {
                gSkewed = FALSE;
                if (path == "/v1/spot/catch") landed(body, avatar);
                else if (path == "/v1/spot/bind") opened(body);
                else if (avatar == gPlayer)
                {
                    gQuota = body;
                    start();
                }
            }
        }
        body = "";
        pump();
    }

    timer()
    {
        integer now = llGetUnixTime();
        if (gFly)
        {
            --gFly;
            showWorm(TRUE, gFly * 0.25);
        }
        if (gGame == HIDDEN && gCroaks > 0)
        {
            --gCroaks;
            if (CROAK != "") llPlaySound(CROAK, 0.6);
            llSetText("*croak*", <0.6, 1.0, 0.5>, 1.0);
            wait();
        }
        else if (gGame == HIDDEN)
        {
            gGame = UP;
            sign();
            showWorm(TRUE, -0.05); // the pull
            showEyes(TRUE);
            llSetTimerEvent(UP_FOR);
        }
        else if (gGame == UP)
        {
            gGame = LATE;
            showEyes(FALSE);
            llSetTimerEvent(GRACE);
        }
        else if (gGame == LATE) miss("Too late! He let go.");
        else if (gGame == SHOWING) endTurn();
        else if (gGame != FREE && now >= gTurnEnds)
        {
            // A catch that is on its way goes on without the player waiting here
            tell(gPlayer, "Your turn is over.");
            endTurn();
        }
        if (gReq != NULL_KEY && now >= gSentAt + 90) failed(); // the reply got lost in a restart
        pump();
    }
}
