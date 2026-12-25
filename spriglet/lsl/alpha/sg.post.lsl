// Spriglet pre-alpha, sg.post: the frog post. It sends one blank to everybody whose baby is waiting. Root link.
// Contents: this script and one blank frog, which the next owner can neither copy nor modify.
// An operator connects it once with a bind token, and can type in tokens for single frogs. Those stay in memory only.

string SERVER = "https://example.invalid"; // no slash at the end. The only place to change it
integer EVERY = 30;    // seconds between two questions to the server
integer SG_CH = -7340217;
integer PAUSE = 60;    // seconds before one person can ask again

// Linkset data: spot.id, spot.key, and spot.token until the bind answered

string gId;
integer gHalt;
integer gGroup;
string gBlank;
list gOut;    // avatar, animal_id: blanks still to be given
list gSent;   // animal_id of blanks that the server does not know about yet
list gAsked;  // avatar, time of Send again
list gTokens; // token, owner it is for, shell that got it or "", time it was sent

list gQueue; // path, extra fields as name|value|..., avatar. The first entry is the one in flight
key gReq;
integer gSentAt;
integer gRetryAt;
integer gWait;
integer gSkew;
integer gSkewed;
integer gNextAt;

integer gMenuCh;
integer gListen;
integer gMenuEnds;
integer gConnect; // the text box asks for the post's own token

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
    string text = "Frog post\nBabies come to your inventory by themselves.\nLost one? Touch me";
    if (gHalt) text = "The frog post is closed";
    else if (gId == "") text = "The frog post is not open yet";
    else if (gBlank == "") text = "The frog post is out of frogs";
    llSetText(text, <1.0, 1.0, 1.0>, 1.0);
}

ready()
{
    gBlank = llGetInventoryName(INVENTORY_OBJECT, 0);
    if (gBlank == "") llOwnerSay("Put one blank frog into me.");
    else if (llGetInventoryPermMask(gBlank, MASK_NEXT) & (PERM_COPY | PERM_MODIFY))
    {
        llOwnerSay("Stop: the next owner of \"" + gBlank + "\" may copy or modify it. Turn both off, then I open.");
        gBlank = "";
    }
    else if (!(llGetInventoryPermMask(gBlank, MASK_OWNER) & PERM_COPY)) llOwnerSay("I need a blank frog that you can copy, or I run out after one.");
    sign();
}

// ---- Server

add(string path, string extra, key avatar) { gQueue += [path, extra, avatar]; }

// Groups cannot own a Spriglet or a frog post (D-010), and the server cannot see it
integer groupOwned()
{
    if (llList2Key(llGetObjectDetails(llGetKey(), [OBJECT_OWNER]), 0) != NULL_KEY)
    {
        gGroup = FALSE;
        return FALSE;
    }
    if (!gGroup) llSay(0, "A group cannot own a frog post.");
    gGroup = TRUE;
    return TRUE;
}

// No answer. Everything here can simply be asked again later.
failed()
{
    gReq = NULL_KEY;
    gWait *= 2;
    if (gWait < 30) gWait = 30;
    if (gWait > 1800) gWait = 1800;
    gRetryAt = llGetUnixTime() + gWait;
    if (llList2String(gQueue, 0) == "/v1/post/next") gQueue = llDeleteSubList(gQueue, 0, 2); // the next one is built fresh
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

pump()
{
    integer now = llGetUnixTime();
    // Blanks first, so the question carries what was given
    if (gId != "" && !gHalt && gBlank != "" && gQueue == [] && gOut == [] && now >= gNextAt && now >= gRetryAt)
    {
        gNextAt = now + EVERY;
        string sent;
        if (gSent != []) sent = "sent|" + llList2Json(JSON_ARRAY, llList2List(gSent, 0, 4));
        add("/v1/post/next", sent, NULL_KEY);
    }
    if (gReq == NULL_KEY && gQueue != [] && !gHalt && now >= gRetryAt && now != gSentAt)
    {
        if (groupOwned()) gRetryAt = now + 300;
        else send();
    }
    float wait = 5.0;
    if (gOut != []) wait = 0.5;
    if (gHalt && !gListen) wait = 0.0;
    llSetTimerEvent(wait);
}

waiting(string body, string extra)
{
    // What was in this question is confirmed
    integer i;
    for (i = llGetListLength(gSent) - 1; i >= 0; --i)
        if (llSubStringIndex(extra, llList2String(gSent, i)) >= 0) gSent = llDeleteSubList(gSent, i, i);
    list found = llJson2List(field(body, "waiting"));
    for (i = 0; i < llGetListLength(found); ++i)
    {
        string one = llList2String(found, i);
        gOut += [field(one, "avatar_id"), field(one, "animal_id")];
    }
}

// One a time, because llGiveInventory may hold the script for two seconds
give()
{
    key who = llList2Key(gOut, 0);
    string animal = llList2String(gOut, 1);
    gOut = llDeleteSubList(gOut, 0, 1);
    llGiveInventory(who, gBlank);
    gSent += animal;
    llInstantMessage(who, "A baby for you! Put the frog from your inventory down near your home. When the little one is grown up, it needs a free place in a home.");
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
    if (path == "/v1/spot/bind") llLinksetDataDelete("spot.token");
    if (code == "SPOT_INACTIVE" || code == "UNAUTHENTICATED" || code == "WRONG_GRID" || code == "OWNER_MISMATCH") gHalt = TRUE;
    if (code == "BAD_REQUEST") gSent = [];
    if (code == "BAD_REQUEST" || code == "NOT_FOUND") gRetryAt = llGetUnixTime() + 1800; // a script bug. Do not repeat it every 30 seconds
    llOwnerSay("The server refused " + path + ": " + code + " " + field(body, "field"));
    sign();
}

// ---- Tokens for operators

stopListening()
{
    if (gListen) llListenRemove(gListen);
    gListen = 0;
}

startListening()
{
    stopListening();
    gMenuCh = -10000 - (integer)llFrand(2000000000.0);
    gListen = llListen(gMenuCh, "", llGetOwner(), "");
    gMenuEnds = llGetUnixTime() + 120;
}

// "token" for the operator's own frog, or "token owner-uuid" for somebody else's
addToken(string text)
{
    list words = llParseString2List(text, [" ", "\n"], []);
    string token = llList2String(words, 0);
    key owner = (key)llToLower(llList2String(words, 1));
    if (llGetListLength(words) < 2) owner = llGetOwner();
    if (token == "") return;
    if (owner == NULL_KEY || llStringLength((string)owner) != 36 || llSubStringIndex(token, "|") >= 0)
    {
        llOwnerSay("I need the token, a space, and the owner's UUID.");
        return;
    }
    gTokens = llList2List([token, (string)owner, "", 0] + gTokens, 0, 39); // ten at most
    llOwnerSay("Ready. The next blank that belongs to secondlife:///app/agent/" + (string)owner + "/about and is put down in this region gets it.");
}

hearBlank(key shell)
{
    list details = llGetObjectDetails(shell, [OBJECT_OWNER, OBJECT_CREATOR]);
    if (llList2Key(details, 1) != llGetCreator()) return;
    string owner = (string)llList2Key(details, 0);
    integer now = llGetUnixTime();
    integer fresh = -1;
    integer i;
    for (i = llGetListLength(gTokens) - 4; i >= 0; i -= 4)
    {
        integer sent = llList2Integer(gTokens, i + 3);
        if (sent && now - sent > 600) gTokens = llDeleteSubList(gTokens, i, i + 3); // he has it by now
    }
    for (i = llGetListLength(gTokens) - 4; i >= 0; i -= 4)
    {
        if (llList2String(gTokens, i + 2) == (string)shell)
        {
            // The message got lost. Same shell, same token
            llRegionSayTo(shell, SG_CH, "SG1|TOKEN|" + llList2String(gTokens, i));
            return;
        }
        if (fresh < 0 && llList2String(gTokens, i + 1) == owner && llList2String(gTokens, i + 2) == "") fresh = i;
    }
    if (fresh < 0) return;
    gTokens = llListReplaceList(gTokens, [(string)shell, now], fresh + 2, fresh + 3);
    llRegionSayTo(shell, SG_CH, "SG1|TOKEN|" + llList2String(gTokens, fresh));
}

sendAgain(key who)
{
    if (gId == "" || gHalt || gBlank == "")
    {
        llRegionSayTo(who, 0, "The frog post is closed right now.");
        return;
    }
    integer now = llGetUnixTime();
    integer at = llListFindList(gAsked, [who]);
    if (at >= 0)
    {
        if (now - llList2Integer(gAsked, at + 1) < PAUSE)
        {
            llRegionSayTo(who, 0, "You just asked. Please look in your inventory first.");
            return;
        }
        gAsked = llDeleteSubList(gAsked, at, at + 1);
    }
    gAsked = llList2List([who, now] + gAsked, 0, 59);
    llRegionSayTo(who, 0, "Let me look for your frogs...");
    add("/v1/post/resend", "avatar_id|" + (string)who, who);
    pump();
}

default
{
    state_entry()
    {
        gReq = NULL_KEY;
        gId = llLinksetDataRead("spot.id");
        if (llSubStringIndex(SERVER, "example.invalid") >= 0)
        {
            gHalt = TRUE;
            llOwnerSay("The server address is not set, so I stay closed. Tokens still work.");
        }
        string token = llLinksetDataRead("spot.token");
        if (token != "" && gId == "") add("/v1/spot/bind", "bind_token|" + token, NULL_KEY);
        ready();
        llListen(SG_CH, "", NULL_KEY, "SG1|BLANK");
        pump();
    }

    on_rez(integer start) { llResetScript(); }

    changed(integer change)
    {
        if (change & CHANGED_OWNER) llResetScript();
        if (change & CHANGED_INVENTORY) ready();
    }

    touch_start(integer count)
    {
        integer i;
        for (i = 0; i < count; ++i)
        {
            key who = llDetectedKey(i);
            if (who == llGetOwner())
            {
                list buttons = ["Send again", "Enter token"];
                if (gId == "") buttons = ["Connect", "Enter token"];
                startListening();
                llDialog(who, "\nTokens waiting: " + (string)(llGetListLength(gTokens) / 4), buttons, gMenuCh);
                pump();
            }
            else sendAgain(who);
        }
    }

    listen(integer channel, string name, key id, string message)
    {
        if (channel == SG_CH) hearBlank(id);
        else if (message == "Send again")
        {
            stopListening();
            sendAgain(id);
        }
        else if (message == "Enter token")
        {
            startListening();
            gConnect = FALSE;
            llTextBox(id, "\nPaste the bind token of a frog. For somebody else's frog add a space and the owner's UUID.", gMenuCh);
        }
        else if (message == "Connect")
        {
            startListening();
            gConnect = TRUE;
            llTextBox(id, "\nPaste the bind token of this post.", gMenuCh);
        }
        else
        {
            stopListening();
            message = llStringTrim(message, STRING_TRIM);
            if (!gConnect) addToken(message);
            else if (gId == "" && gQueue == [] && message != "" && llSubStringIndex(message, "|") < 0)
            {
                llLinksetDataWrite("spot.token", message);
                add("/v1/spot/bind", "bind_token|" + message, NULL_KEY);
                pump();
            }
        }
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
                if (path == "/v1/post/next") waiting(body, extra);
                else if (path == "/v1/spot/bind") opened(body);
                else if (path == "/v1/post/resend")
                {
                    if ((integer)field(body, "queued")) llRegionSayTo(avatar, 0, "Found! It comes to your inventory in a moment.");
                    else llRegionSayTo(avatar, 0, "No frog is waiting for you. All of them have been put down already.");
                    gNextAt = 0;
                }
            }
        }
        body = "";
        pump();
    }

    timer()
    {
        integer now = llGetUnixTime();
        if (gReq != NULL_KEY && now >= gSentAt + 90) failed(); // the reply got lost in a restart
        if (gListen && now >= gMenuEnds) stopListening();
        if (gOut != [] && gBlank != "") give();
        pump();
    }
}
