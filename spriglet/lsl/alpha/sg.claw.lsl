// Spriglet pre-alpha, sg.claw: the claw machine. Two touches: the claw glides, a second touch lowers it. Root link.
// One game costs frog coins, which are only a number at the server. There is no money event here and there never may be:
// coins cannot be bought, sold or turned into L$.
// This script judges the hit. The server takes the coins and picks the prize.
// Contents: this script and one object for each prize, named by its item code: Spriglet ducky hat for ducky_hat. PRIZES has them all.
// Optional links: sg_claw, which moves on the rail, and sg_prize, which hangs under the claw and then lies in the tray.

string SERVER = "https://example.invalid"; // no slash at the end. The only place to change it

// ==== SETTINGS. The places are from art/alpha/claw/layout.json ====
vector RAIL_A = <0.03328, -0.23567, 0.43446>; // where the claw turns around, from the middle of the root
vector RAIL_B = <0.03328, 0.23433, 0.43446>;
float DOWN = 0.33;                // meters it goes down
vector CARRIED = <0.0, 0.0, -0.3157>;         // sg_prize from the middle of the claw
vector TRAY = <0.48392, -0.11567, -0.71929>;  // sg_prize in the tray
list GIFTS_AT = [0.22, 0.57, 0.95]; // where gifts lie on the rail, 0 is RAIL_A and 1 is RAIL_B
float HIT = 0.08;                 // this near is a hit, on the same scale
float ROUND = 4.0;                // seconds from A to B
float STEP = 0.1;                 // seconds between two positions
integer PRICE = 5;                // coins, only for the texts. The server takes them
integer TRIES = 3;
integer TIMEOUT = 60;             // seconds for one player
string ODDS = "a bug 50%, worm soup 15%, a strawberry or garden hat 33%, a hat with a boost 2%";
// ==== END ====

list PRIZES = ["fruit_fly", "a fruit fly", "cricket", "a cricket", "worm", "a worm", "moth", "a moth", "soup", "a bowl of worm soup",
    "strawberry_hat", "a strawberry hat", "garden_hat", "a garden hat", "ducky_hat", "a ducky hat", "wizard_hat", "a wizard hat",
    "sheriff_hat", "a sheriff hat", "propeller_cap", "a propeller cap"];
vector WHITE = <1.0, 1.0, 1.0>;

// Linkset data: spot.id, spot.key, spot.token until the bind answered, and
// claw.p.<avatar> = request_id|1 or 0 for a hit, of a game the server has not answered

string gId;
integer gHalt;
integer gGroup;

// What the game is doing
integer FREE = 0;
integer ASKING = 1;  // how many coins?
integer GLIDING = 2;
integer LOWERED = 3;
integer PAYING = 4;  // the server picks the prize
integer CARRYING = 5;
integer gGame;
key gPlayer;
integer gTurnEnds;
integer gTries;
integer gHit;
integer gCoins;
float gAt;     // place on the rail
float gWay;    // 1.0 or -1.0

list gQueue; // path, extra fields as name|value|..., avatar. The first entry is the one in flight
key gReq;
integer gSentAt;
integer gRetryAt;
integer gWait;
integer gSkew;
integer gSkewed;

integer gClaw;
integer gPrize;
integer gFace; // of sg_prize, what the claw carries
integer gMenuCh;
integer gListen;

tell(key who, string text) { llRegionSayTo(who, 0, text); }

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
    string text = "Claw machine\n" + (string)PRICE + " frog coins a game. Touch to play\nCoins bite at the frog spots";
    if (gHalt) text = "This claw machine is closed";
    else if (gId == "") text = "This claw machine is not open yet";
    else if (gGame != FREE)
    {
        text = llGetDisplayName(gPlayer) + " plays";
        if (gGame != ASKING) text += "\nCoins: " + (string)gCoins + "   Tries: " + (string)gTries;
    }
    llSetText(text, WHITE, 1.0);
}

vector clawPlace() { return RAIL_A + (RAIL_B - RAIL_A) * gAt; }

showClaw(integer lowered)
{
    if (gClaw) llSetLinkPrimitiveParamsFast(gClaw, [PRIM_POS_LOCAL, clawPlace() - <0.0, 0.0, DOWN * lowered>]);
}

// One face of sg_prize for each gift, or -1 for none
showPrize(integer side, vector place)
{
    if (!gPrize) return;
    list params = [PRIM_POS_LOCAL, place, PRIM_COLOR, ALL_SIDES, WHITE, 0.0];
    if (side >= 0) params += [PRIM_COLOR, side, WHITE, 1.0];
    llSetLinkPrimitiveParamsFast(gPrize, params);
}

endTurn()
{
    gGame = FREE;
    gPlayer = NULL_KEY;
    showClaw(FALSE);
    sign();
}

// ---- Server

add(string path, string extra, key avatar) { gQueue += [path, extra, avatar]; }

// Groups cannot own a Spriglet or a claw machine (D-010), and the server cannot see it
integer groupOwned()
{
    if (llList2Key(llGetObjectDetails(llGetKey(), [OBJECT_OWNER]), 0) != NULL_KEY)
    {
        gGroup = FALSE;
        return FALSE;
    }
    if (!gGroup) llSay(0, "A group cannot own a claw machine.");
    gGroup = TRUE;
    return TRUE;
}

addGame(key avatar)
{
    integer i;
    for (i = 0; i < llGetListLength(gQueue); i += 3)
        if (llList2String(gQueue, i) == "/v1/claw/play" && llList2Key(gQueue, i + 2) == avatar) return;
    list open = llParseString2List(llLinksetDataRead("claw.p." + (string)avatar), ["|"], []);
    string hit = JSON_FALSE;
    if (llList2String(open, 1) == "1") hit = JSON_TRUE;
    add("/v1/claw/play", "avatar_id|" + (string)avatar + "|request_id|" + llList2String(open, 0) + "|hit|" + hit, avatar);
}

// No answer. A game is repeated with the same request_id until the server answers, so it is paid once and gives one prize.
failed()
{
    gReq = NULL_KEY;
    gWait *= 2;
    if (gWait < 30) gWait = 30;
    if (gWait > 1800) gWait = 1800;
    gRetryAt = llGetUnixTime() + gWait;

    key avatar = llList2Key(gQueue, 2);
    if (llList2String(gQueue, 0) == "/v1/shop/quota")
    {
        gQueue = llDeleteSubList(gQueue, 0, 2);
        tell(avatar, "The claw machine is dreaming. No coins were taken. Please try again in a few minutes.");
        if (gPlayer == avatar) endTurn();
    }
    else if (gGame == PAYING && gPlayer == avatar)
    {
        tell(avatar, "The claw machine needs a moment. Your prize comes to your inventory by itself.");
        endTurn();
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

// One request at a time and at most one a second. While the claw moves the game owns the timer.
pump()
{
    integer now = llGetUnixTime();
    if (gReq == NULL_KEY && gQueue != [] && !gHalt && now >= gRetryAt && now != gSentAt)
    {
        if (groupOwned()) gRetryAt = now + 300;
        else send();
    }
    if (gGame == GLIDING || gGame == LOWERED || gGame == CARRYING) return;
    float wait;
    if (gQueue != [] && !gHalt)
    {
        wait = (float)(gRetryAt - now);
        if (gReq != NULL_KEY) wait = (float)(gSentAt + 90 - now);
        if (wait < 1.5) wait = 1.5;
    }
    llSetTimerEvent(wait);
}

// ---- The game

begin(key who)
{
    gPlayer = who;
    gGame = ASKING;
    showPrize(-1, TRAY);
    add("/v1/shop/quota", "avatar_id|" + (string)who, who);
    sign();
}

glide()
{
    gGame = GLIDING;
    sign();
    llSetTimerEvent(STEP);
}

start(integer coins)
{
    if (gGame != ASKING) return;
    gCoins = coins;
    tell(gPlayer, "You have " + (string)coins + " coins, a game costs " + (string)PRICE + ". Inside: " + ODDS + ". The very first game gives a strawberry hat or a garden hat.");
    if (coins < PRICE)
    {
        tell(gPlayer, "You need more coins. They bite at the frog spots, a few every day.");
        endTurn();
        return;
    }
    tell(gPlayer, "Touch the machine when the claw is above a gift. You have " + (string)TRIES + " tries.");
    gTries = TRIES;
    gAt = 0.0;
    gWay = 1.0;
    gTurnEnds = llGetUnixTime() + TIMEOUT;
    glide();
}

// Writes a request down before it is sent. FALSE if it cannot be stored: never send what we cannot repeat
integer noted(string record, string value)
{
    llLinksetDataWrite(record, value);
    return llLinksetDataRead(record) == value;
}

// The turn is decided. Write it down, then let the server take the coins and pick
pay(integer hit)
{
    string name = "claw.p." + (string)gPlayer;
    if (!noted(name, (string)llGenerateKey() + "|" + (string)hit))
    {
        tell(gPlayer, "The claw machine is full of notes. No coins were taken. Please tell its owner.");
        endTurn();
        return;
    }
    gHit = hit;
    gGame = PAYING;
    addGame(gPlayer);
}

judge()
{
    integer hit;
    integer i;
    for (i = 0; i < llGetListLength(GIFTS_AT); ++i)
        if (llFabs(gAt - llList2Float(GIFTS_AT, i)) <= HIT) hit = TRUE;
    showClaw(FALSE);
    if (hit) tell(gPlayer, "It holds something!");
    else --gTries;
    if (hit) pay(TRUE);
    else if (gTries < 1)
    {
        tell(gPlayer, "Missed three times. But look, something falls out...");
        pay(FALSE);
    }
    else
    {
        tell(gPlayer, "Missed! Tries left: " + (string)gTries);
        glide();
    }
}

// What an object is called in here and in the player's inventory: "Spriglet ducky hat" for ducky_hat
string named(string code) { return "Spriglet " + llDumpList2String(llParseString2List(code, ["_"], []), " "); }

// Hands over what the server gave. The record goes before the object, so a reset in between never gives a second one
hand(string record, key avatar, string code, string text)
{
    if (llGetInventoryType(named(code)) != INVENTORY_OBJECT)
    {
        // The record stays, so the same request is asked again when the owner has put one in
        llOwnerSay("I have no object named " + named(code) + ". secondlife:///app/agent/" + (string)avatar + "/about waits for one.");
        tell(avatar, "I ran out of what you should get now. I told my owner. You get it as soon as I have one.");
        return;
    }
    llLinksetDataDelete(record);
    tell(avatar, text);
    llGiveInventory(avatar, named(code));
}

// Everything the machine hands out must be here, copyable for its owner and for nobody else
checkContents(list codes)
{
    integer i;
    for (i = 0; i < llGetListLength(codes); ++i)
    {
        string name = named(llList2String(codes, i));
        if (llGetInventoryType(name) != INVENTORY_OBJECT) llOwnerSay("Missing: " + name);
        else if (!(llGetInventoryPermMask(name, MASK_OWNER) & PERM_COPY)) llOwnerSay("I need a \"" + name + "\" that you can copy.");
        else if (llGetInventoryPermMask(name, MASK_NEXT) & (PERM_COPY | PERM_TRANSFER)) llOwnerSay("The next owner of \"" + name + "\" may copy it or pass it on. Turn both off.");
    }
}

won(string body, key avatar)
{
    integer playing = gPlayer == avatar && gGame == PAYING; // not a prize that comes late
    string record = "claw.p." + (string)avatar;
    string code = field(body, "item_code");
    if (field(body, "kind") == "coins")
    {
        llLinksetDataDelete(record);
        if (playing) endTurn();
        tell(avatar, "A hat! But you have won both of these already, so your " + (string)PRICE + " coins came back. You have " + field(body, "coins") + ".");
        return;
    }
    string name = code;
    integer at = llListFindList(PRIZES, [code]);
    if (at >= 0) name = llList2String(PRIZES, at + 1);
    at = at / 2 - 3; // the four bugs share face 0 of sg_prize
    if (at < 0) at = 0;
    if (playing && gHit)
    {
        gGame = CARRYING;
        gFace = at;
        showPrize(at, clawPlace() + CARRIED);
        llSetTimerEvent(1.5);
    }
    else if (playing)
    {
        showPrize(at, TRAY);
        endTurn();
    }
    hand(record, avatar, code, "You won " + name + "! It is in your inventory. Put it down near your frog. Coins left: " + field(body, "coins") + ".");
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
    if (path == "/v1/claw/play") llLinksetDataDelete("claw.p." + (string)avatar);
    else if (path == "/v1/spot/bind") llLinksetDataDelete("spot.token");

    if (code == "NO_COINS") tell(avatar, "You have " + field(body, "coins") + " coins and need " + field(body, "price") + ". Nothing was taken.");
    else
    {
        if (code == "SPOT_INACTIVE" || code == "UNAUTHENTICATED" || code == "WRONG_GRID" || code == "OWNER_MISMATCH") gHalt = TRUE;
        llOwnerSay("The server refused " + path + ": " + code + " " + field(body, "field"));
        if (avatar != NULL_KEY) tell(avatar, "The claw machine has a problem and told its owner. No coins were taken.");
    }
    if (gPlayer == avatar) endTurn();
    sign();
}

// Checks the contents, and asks again about games that were never answered or whose prize was missing
setup()
{
    checkContents(llList2ListStrided(PRIZES, 0, -1, 2));
    if (gId == "") return;
    list open = llLinksetDataFindKeys("^claw\\.p\\.", 0, 20);
    integer i;
    for (i = 0; i < llGetListLength(open); ++i) addGame((key)llGetSubString(llList2String(open, i), 7, -1));
}

default
{
    state_entry()
    {
        gReq = gPlayer = NULL_KEY;
        gId = llLinksetDataRead("spot.id");
        integer i;
        for (i = llGetNumberOfPrims(); i > 1; --i)
        {
            if (llGetLinkName(i) == "sg_claw") gClaw = i;
            else if (llGetLinkName(i) == "sg_prize") gPrize = i;
        }
        if (llSubStringIndex(SERVER, "example.invalid") >= 0)
        {
            gHalt = TRUE;
            llOwnerSay("The server address is not set, so the claw machine stays closed.");
        }
        setup();
        showPrize(-1, TRAY);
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
            pump();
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
                llTextBox(who, "\nPaste the bind token of this claw machine.", gMenuCh);
            }
            else if (gId == "" || gHalt) tell(who, "The claw machine is closed right now.");
            else if (gGame == FREE)
            {
                if (llLinksetDataRead("claw.p." + (string)who) != "")
                {
                    tell(who, "Your last prize is still on its way to your inventory.");
                    addGame(who); // does nothing if it is waiting already
                }
                else if (gRetryAt > llGetUnixTime()) tell(who, "The claw machine is dreaming. Please try again in a few minutes.");
                else begin(who);
                pump();
            }
            else if (who != gPlayer) tell(who, "Somebody is playing. It is your turn in a moment.");
            else if (gGame == GLIDING)
            {
                gGame = LOWERED;
                showClaw(TRUE);
                llSetTimerEvent(1.0);
            }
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
                if (path == "/v1/claw/play") won(body, avatar);
                else if (path == "/v1/spot/bind") opened(body);
                else if (avatar == gPlayer) start((integer)field(body, "coins"));
            }
        }
        body = "";
        pump();
    }

    timer()
    {
        integer now = llGetUnixTime();
        if (gGame == GLIDING && now >= gTurnEnds)
        {
            tell(gPlayer, "Your turn is over. No coins were taken.");
            endTurn();
        }
        else if (gGame == GLIDING)
        {
            gAt += gWay * STEP / ROUND;
            if (gAt >= 1.0) gWay = -1.0;
            else if (gAt <= 0.0) gWay = 1.0;
            showClaw(FALSE);
        }
        else if (gGame == LOWERED) judge();
        else if (gGame == CARRYING)
        {
            showPrize(gFace, TRAY);
            endTurn();
        }
        if (gReq != NULL_KEY && now >= gSentAt + 90) failed(); // the reply got lost in a restart
        pump();
    }
}
