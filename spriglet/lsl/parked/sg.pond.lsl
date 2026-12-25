// PARKED. Replaced by alpha/sg.catch.lsl (D-026). Unfinished: never run in world, link name sg_pond_eyes is not in the spec, and wild stages follow older dates.
// Spriglet pre-alpha, sg.pond: catch a frog, twice a week. Root link.
// Always free: there is no money event here and there never may be, because no payment may lead to a random frog.
// The pond judges the timing. The server judges the quota and picks the frog.
// Contents: this script and one blank frog, no copy and no modify for the next owner.
// Optional link: sg_pond_eyes, two eyes in one link, built where they should look out of the water.

string SERVER = "https://example.invalid"; // no slash at the end. The only place to change it

// ==== GAME, all guesses ====
float UP_FOR = 1.6;     // seconds the eyes stay up
float GRACE = 0.4;      // extra time for a slow connection
float WAIT_MIN = 2.0;   // seconds before they come up
float WAIT_MORE = 4.0;
integer TRIES = 3;
integer TIMEOUT = 60;   // seconds before a silent player loses the turn
float SPREAD = 0.35;    // how far from the middle the eyes may come up, as part of the pond's size
// ==== END ====

integer SG_CH = -7340217;

// Linkset data: pond.id, pond.key, pond.token until the bind answered, and
// pond.c.<avatar> = request_id of a catch the server has not answered

string gId;
integer gHalt;
integer gGroup;
string gBlank;

// What the game is doing
integer FREE = 0;
integer CHOOSING = 1; // the player has the menu
integer ASKING = 2;   // quota request before the cast
integer HIDDEN = 3;
integer UP = 4;
integer LATE = 5;     // eyes are down, a late touch still counts
integer LANDING = 6;  // catch request
integer gGame;
key gPlayer;
integer gTurnEnds;
integer gTries;

list gQueue; // path, extra fields as name|value|..., avatar, shell. The first entry is the one in flight
key gReq;
integer gSentAt;
integer gRetryAt;
integer gWait;
integer gSkew;
integer gSkewed;

list gServed; // shell, no new token before this time
list gGiven;  // avatar, time of the last blank frog
integer gEyes;
vector gEyesAt;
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
    string text = "Spriglet pond\nTouch to throw a net. Always free";
    if (gHalt) text = "This pond is closed";
    else if (gId == "") text = "This pond is not open yet";
    else if (gBlank == "") text = "All frogs are asleep";
    else if (gGame != FREE) text = llGetDisplayName(gPlayer) + " is fishing";
    llSetText(text, <1.0, 1.0, 1.0>, 1.0);
}

showEyes(integer up)
{
    if (!gEyes)
    {
        if (up) llSetText("( o )( o )", <0.6, 1.0, 0.5>, 1.0);
        else sign();
        return;
    }
    list params = [PRIM_COLOR, ALL_SIDES, <1.0, 1.0, 1.0>, (float)up];
    if (up)
    {
        vector size = llGetScale();
        float angle = llFrand(TWO_PI);
        float far = llFrand(SPREAD);
        params += [PRIM_POS_LOCAL, <llCos(angle) * far * size.x, llSin(angle) * far * size.y, gEyesAt.z>];
    }
    llSetLinkPrimitiveParamsFast(gEyes, params);
}

endTurn()
{
    if (gListen) llListenRemove(gListen);
    gListen = 0;
    gGame = FREE;
    gPlayer = NULL_KEY;
    showEyes(FALSE);
    sign();
}

// ---- Server

add(string path, string extra, key avatar, key shell) { gQueue += [path, extra, avatar, shell]; }

integer waitingFor(string path, key avatar)
{
    integer i;
    for (i = 0; i < llGetListLength(gQueue); i += 4)
        if (llList2String(gQueue, i) == path && llList2Key(gQueue, i + 2) == avatar) return TRUE;
    return FALSE;
}

addCatch(key avatar)
{
    if (waitingFor("/v1/pond/catch", avatar)) return;
    add("/v1/pond/catch", "avatar_id|" + (string)avatar + "|request_id|" + llLinksetDataRead("pond.c." + (string)avatar), avatar, NULL_KEY);
}

// Groups cannot own a Spriglet or a pond (D-010), and the server cannot see it
integer groupOwned()
{
    if (llList2Key(llGetObjectDetails(llGetKey(), [OBJECT_OWNER]), 0) != NULL_KEY)
    {
        gGroup = FALSE;
        return FALSE;
    }
    if (!gGroup) llSay(0, "A group cannot own a Spriglet pond.");
    gGroup = TRUE;
    return TRUE;
}

// No answer. A catch is repeated with the same request_id until the server answers; players can ask again for the rest.
failed()
{
    gReq = NULL_KEY;
    gWait *= 2;
    if (gWait < 30) gWait = 30;
    if (gWait > 1800) gWait = 1800;
    gRetryAt = llGetUnixTime() + gWait;

    string path = llList2String(gQueue, 0);
    key avatar = llList2Key(gQueue, 2);
    if (path == "/v1/pond/catch")
    {
        if (gGame == LANDING && gPlayer == avatar)
        {
            tell(avatar, "Something is in the net, but the pond needs a moment. Touch it later and choose My frogs.");
            endTurn();
        }
    }
    else if (path != "/v1/pond/bind")
    {
        gQueue = llDeleteSubList(gQueue, 0, 3);
        if (path == "/v1/pond/quota")
        {
            tell(avatar, "The pond is dreaming. Please try again in a few minutes.");
            if (gPlayer == avatar) endTurn();
        }
    }
}

send()
{
    string path = llList2String(gQueue, 0);
    integer open = path == "/v1/pond/bind"; // the only request without a signature
    list fields;
    if (!open) fields = ["pond_id", gId];
    fields += ["region", llGetRegionName()];
    if (!open) fields += ["sent_at", llGetUnixTime() + gSkew];
    fields += llParseStringKeepNulls(llList2String(gQueue, 1), ["|"], []);
    string body = llList2Json(JSON_OBJECT, fields);

    list options = [HTTP_METHOD, "POST", HTTP_MIMETYPE, "application/json;charset=utf-8", HTTP_ACCEPT, "application/json",
        HTTP_VERBOSE_THROTTLE, FALSE];
    if (!open) options += [HTTP_CUSTOM_HEADER, "X-Spriglet-Signature", llHMAC(llLinksetDataRead("pond.key"),
        "SPRIGLET1\n" + path + "\n" + (string)llGetKey() + "\n" + (string)llGetOwner() + "\n" + body, "sha256")];
    gSentAt = llGetUnixTime();
    gReq = llHTTPRequest(SERVER + path, options, body);
    if (gReq == NULL_KEY) failed(); // throttled
}

// One request at a time and at most one a second stays well under 25 in 20 seconds.
// While the eyes are in play the game owns the timer.
pump()
{
    integer now = llGetUnixTime();
    if (gReq == NULL_KEY && gQueue != [] && !gHalt && now >= gRetryAt && now != gSentAt)
    {
        if (groupOwned()) gRetryAt = now + 300;
        else send();
    }
    if (gGame >= HIDDEN && gGame <= LATE) return;
    float wait;
    if (gQueue != [] && !gHalt)
    {
        wait = (float)(gRetryAt - now);
        if (gReq != NULL_KEY) wait = (float)(gSentAt + 90 - now);
        if (wait < 1.5) wait = 1.5;
    }
    if (gGame != FREE && (wait == 0.0 || wait > 5.0)) wait = 5.0; // to notice a player who left
    llSetTimerEvent(wait);
}

// ---- Handing out

giveBlank(key who)
{
    integer now = llGetUnixTime();
    integer at = llListFindList(gGiven, [who]);
    if (at >= 0)
    {
        if (now - llList2Integer(gGiven, at + 1) < 60) return;
        gGiven = llDeleteSubList(gGiven, at, at + 1);
    }
    if (gBlank == "") return;
    gGiven = llList2List([who, now] + gGiven, 0, 39);
    tell(who, "Here is a sleeping frog. Put him down in this region and he wakes up. If he is lost, touch the pond and choose My frogs.");
    llGiveInventory(who, gBlank);
}

hearBlank(key shell)
{
    if (gId == "" || gHalt) return;
    list details = llGetObjectDetails(shell, [OBJECT_OWNER, OBJECT_CREATOR]);
    key owner = llList2Key(details, 0);
    if (llList2Key(details, 1) != llGetCreator() || owner == NULL_KEY || owner == "") return;
    integer now = llGetUnixTime();
    integer at = llListFindList(gServed, [shell]);
    if (at >= 0)
    {
        if (now < llList2Integer(gServed, at + 1)) return;
        gServed = llDeleteSubList(gServed, at, at + 1);
    }
    // A new token cancels the older one, so two shells of one person take turns
    if (now < gRetryAt || waitingFor("/v1/pond/deliver", owner) || llGetListLength(gQueue) > 60) return;
    gServed = llList2List([shell, now + 90] + gServed, 0, 59);
    add("/v1/pond/deliver", "avatar_id|" + (string)owner, owner, shell);
    pump();
}

// ---- The game

menu()
{
    if (!gListen)
    {
        gMenuCh = -10000 - (integer)llFrand(2000000000.0);
        gListen = llListen(gMenuCh, "", gPlayer, "");
    }
    gGame = CHOOSING;
    gTurnEnds = llGetUnixTime() + TIMEOUT;
    sign();
    llDialog(gPlayer, "\nThrow your net, then touch the pond while two eyes look at you. You have " + (string)TRIES
        + " tries. A miss costs nothing. You can catch two frogs a week, always for free.", ["Throw net", "My frogs", "Leave"], gMenuCh);
}

hide()
{
    gGame = HIDDEN;
    showEyes(FALSE);
    llSetTimerEvent(WAIT_MIN + llFrand(WAIT_MORE));
}

miss(string why)
{
    --gTries;
    if (gTries > 0)
    {
        tell(gPlayer, why + " Tries left: " + (string)gTries);
        hide();
    }
    else
    {
        tell(gPlayer, why + " He got away. It costs nothing, so try again!");
        endTurn();
        pump();
    }
}

caught()
{
    string name = "pond.c." + (string)gPlayer;
    if (llLinksetDataRead(name) == "") llLinksetDataWrite(name, (string)llGenerateKey());
    if (llLinksetDataRead(name) == "") // never send what we cannot repeat
    {
        tell(gPlayer, "The pond is full of notes and cannot write down your catch. Please tell its owner.");
        endTurn();
        return;
    }
    gGame = LANDING;
    gTurnEnds = llGetUnixTime() + TIMEOUT;
    showEyes(FALSE);
    tell(gPlayer, "Splash! Got him!");
    addCatch(gPlayer);
}

string days(string until)
{
    integer left = (integer)until - llGetUnixTime() - gSkew;
    if (left > 172800) return (string)(left / 86400) + " days";
    if (left < 0) left = 0;
    return (string)(left / 3600 + 1) + " hours";
}

quota(string body, key avatar, string why)
{
    integer left = (integer)field(body, "left");
    integer pending = (integer)field(body, "pending");
    if (why == "cast")
    {
        if (gPlayer != avatar || gGame != ASKING) return;
        if (left > 0)
        {
            tell(avatar, "The net is in the water. Wait for the eyes...");
            gTries = TRIES;
            hide();
            return;
        }
        tell(avatar, "You caught your frogs for this week. The pond is open to you again in " + days(field(body, "resets_at")) + ".");
    }
    else tell(avatar, "Catches left this week: " + (string)left + ". Frogs waiting for you to put them down: " + (string)pending + ".");
    if (gPlayer == avatar) endTurn();
    if (pending > 0) giveBlank(avatar);
}

landed(string body, key avatar)
{
    llLinksetDataDelete("pond.c." + (string)avatar);
    string child = "boy";
    if (field(body, "sex") == "f") child = "girl";
    tell(avatar, "You caught " + field(body, "name") + ", a wild " + child + "! Catches left this week: " + field(body, "left") + ".");
    if (gPlayer == avatar && gGame == LANDING) endTurn();
    giveBlank(avatar);
}

opened(string body)
{
    string id = field(body, "pond_id");
    string secret = field(body, "pond_key");
    if (id == "" || secret == "")
    {
        llOwnerSay("The server's bind reply was incomplete.");
        return;
    }
    llLinksetDataWrite("pond.key", secret);
    llLinksetDataWrite("pond.id", id);
    if (llLinksetDataRead("pond.key") != secret || llLinksetDataRead("pond.id") != id)
    {
        llOwnerSay("I could not store my identity. Ask for a new token.");
        return;
    }
    llLinksetDataDelete("pond.token");
    gId = id;
    llOwnerSay("The pond is open.");
    sign();
}

refused(string path, string extra, key avatar, key shell, string body, string code)
{
    if (code == "CLOCK_SKEW" && !gSkewed)
    {
        gSkewed = TRUE;
        gSkew = (integer)field(body, "server_time") - llGetUnixTime();
        gQueue = [path, extra, avatar, shell] + gQueue;
        return;
    }
    if (path == "/v1/pond/catch") llLinksetDataDelete("pond.c." + (string)avatar);
    else if (path == "/v1/pond/bind") llLinksetDataDelete("pond.token");

    if (code == "NOTHING_PENDING") // a shell for a parent's baby, or an extra one. Leave it alone for a while
    {
        integer at = llListFindList(gServed, [shell]);
        if (at >= 0) gServed = llListReplaceList(gServed, [llGetUnixTime() + 600], at + 1, at + 1);
        return;
    }
    if (code == "CATCH_LIMIT")
        tell(avatar, "You caught your frogs for this week. The pond is open to you again in " + days(field(body, "resets_at")) + ".");
    else
    {
        if (code == "POND_INACTIVE" || code == "UNAUTHENTICATED" || code == "WRONG_GRID" || code == "INSTANCE_REVOKED" || code == "EPOCH_AHEAD")
            gHalt = TRUE;
        llOwnerSay("The server refused " + path + ": " + code + " " + field(body, "field"));
        if (avatar != NULL_KEY) tell(avatar, "The pond has a problem and told its owner.");
    }
    if (gPlayer == avatar) endTurn();
    sign();
}

setup()
{
    gBlank = llGetInventoryName(INVENTORY_OBJECT, 0);
    if (gBlank == "") llOwnerSay("Put one blank frog into the pond.");
    else if (llGetInventoryPermMask(gBlank, MASK_NEXT) & (PERM_COPY | PERM_MODIFY))
        llOwnerSay("Stop: the next owner of \"" + gBlank + "\" may copy or modify it. Turn both off before anybody plays.");
    else if (!(llGetInventoryPermMask(gBlank, MASK_OWNER) & PERM_COPY)) llOwnerSay("I need a blank frog that you can copy.");
}

default
{
    state_entry()
    {
        gReq = gPlayer = NULL_KEY;
        gId = llLinksetDataRead("pond.id");
        integer i;
        for (i = llGetNumberOfPrims(); i > 1; --i)
            if (llGetLinkName(i) == "sg_pond_eyes") gEyes = i;
        if (gEyes) gEyesAt = llList2Vector(llGetLinkPrimitiveParams(gEyes, [PRIM_POS_LOCAL]), 0);
        if (llSubStringIndex(SERVER, "example.invalid") >= 0)
        {
            gHalt = TRUE;
            llOwnerSay("The server address is not set, so the pond stays closed.");
        }
        setup();

        // Catches from before the reset that never got an answer
        list open = llLinksetDataFindKeys("^pond\\.c\\.", 0, 20);
        for (i = 0; i < llGetListLength(open) && gId != ""; ++i)
            addCatch((key)llGetSubString(llList2String(open, i), 7, -1));
        string token = llLinksetDataRead("pond.token");
        if (token != "" && gId == "") add("/v1/pond/bind", "bind_token|" + token, NULL_KEY, NULL_KEY);

        llListen(SG_CH, "", NULL_KEY, "SG1|BLANK");
        showEyes(FALSE);
        sign();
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
                llTextBox(who, "\nPaste the pond's bind token.", gMenuCh);
            }
            else if (gId == "" || gHalt || gBlank == "") tell(who, "The pond is closed right now.");
            else if (gGame == FREE)
            {
                gPlayer = who;
                menu();
                pump();
            }
            else if (who != gPlayer) tell(who, "Somebody is fishing. It is your turn in a moment.");
            else if (gGame == CHOOSING) menu();
            else if (gGame == UP || gGame == LATE)
            {
                caught();
                pump();
            }
            else if (gGame == HIDDEN) miss("Too early, you scared him.");
        }
    }

    listen(integer channel, string name, key id, string message)
    {
        if (channel == SG_CH)
        {
            hearBlank(id);
            return;
        }
        if (gId == "") // the operator's text box
        {
            llListenRemove(gListen);
            gListen = 0;
            string token = llStringTrim(message, STRING_TRIM);
            if (token == "" || llSubStringIndex(token, "|") >= 0 || gQueue != []) return;
            llLinksetDataWrite("pond.token", token);
            add("/v1/pond/bind", "bind_token|" + token, NULL_KEY, NULL_KEY);
            pump();
            return;
        }
        if (id != gPlayer || gGame != CHOOSING) return;
        if (message == "Leave") endTurn();
        else if (llLinksetDataRead("pond.c." + (string)id) != "")
        {
            tell(id, "Your last catch is still on its way to land. Please come back in a few minutes.");
            endTurn();
        }
        else if (gRetryAt > llGetUnixTime())
        {
            tell(id, "The pond is dreaming. Please try again in a few minutes.");
            endTurn();
        }
        else
        {
            string why = "mine";
            if (message == "Throw net") why = "cast";
            gGame = ASKING;
            gTurnEnds = llGetUnixTime() + TIMEOUT;
            // The shell place carries the reason; a quota request has no shell
            gQueue += ["/v1/pond/quota", "avatar_id|" + (string)id, id, why];
        }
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
            string shell = llList2String(gQueue, 3);
            gQueue = llDeleteSubList(gQueue, 0, 3);
            gWait = 0;
            gRetryAt = 0;
            if (!good) refused(path, extra, avatar, (key)shell, body, code);
            else
            {
                gSkewed = FALSE;
                if (path == "/v1/pond/quota") quota(body, avatar, shell);
                else if (path == "/v1/pond/catch") landed(body, avatar);
                else if (path == "/v1/pond/deliver") llRegionSayTo((key)shell, SG_CH, "SG1|TOKEN|" + field(body, "bind_token"));
                else if (path == "/v1/pond/bind") opened(body);
            }
        }
        body = "";
        pump();
    }

    timer()
    {
        integer now = llGetUnixTime();
        if (gGame == HIDDEN)
        {
            gGame = UP;
            showEyes(TRUE);
            llSetTimerEvent(UP_FOR);
        }
        else if (gGame == UP)
        {
            gGame = LATE;
            showEyes(FALSE);
            llSetTimerEvent(GRACE);
        }
        else if (gGame == LATE) miss("Too late.");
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
