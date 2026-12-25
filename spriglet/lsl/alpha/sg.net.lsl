// Spriglet pre-alpha, sg.net: the frog's only line to the server. Root link, next to sg.life, sg.look and sg.menu.
// Contract: docs/spriglet/game-rules-v2.md and spriglet/cloud/PROTOCOL.md. sg.menu puts refusals into words.
// Owner command: /7340 checkin

string SERVER = "https://example.invalid"; // no slash at the end. The only place to change it
string RULES = "2.0.0-alpha.1";            // the ruleset sg.menu explains to the owner
string MANIFEST = "2.0.0-alpha.1";         // the manifest_version this frog was built for

integer SG_CH = -7340217;
integer CMD_CH = 7340;
integer TO_NET = 7340218;  // link messages from sg.menu
integer TO_FROG = 7340219; // link messages for sg.life, sg.look and sg.menu

// Linkset data. It outlives resets and transfers.
// sg.id sg.key sg.epoch   identity
// sg.blank                blank key, signs claims. Typed in by the operator, see README. Gone once he has a name
// sg.token                operator's bind token until the bind has answered
// sg.breed                request_id|partner_id|ruleset of an unanswered breed
// sg.gift                 request_id|kind|item_code|item or home of an unanswered gift or meal
// sg.wear                 request_id|item_code of an unanswered change of clothes
// sg.free                 request_id of an unanswered goodbye
// sg.done                 items and meals already used up, in case TAKEN or ATE was lost
// sg.look                 JSON, gene to allele
// sg.state                name|sex|stage|next_stage_at|trust|trust_level|hunger|sick|origin|breeds_left|cooldown_until|matures_at
//                         |wearing|boost_until|gifts_left|wardrobe, codes with commas
// sg.und                  undelivered child IDs
// sg.parents              names of mom and dad, for a frog who was bred
// sg.hi                   the owner who has been told how to win his trust, see sg.menu
// sg.owner                last owner
// sg.home sg.near sg.in   his place in a house, see sg.life

string gId;
integer gHalt;  // no more requests until a rez or reset
integer gGroup; // the group warning was given

list gQueue; // path, extra fields as name|value|..., item object key. The first entry is the one in flight
key gReq;
integer gSentAt;
integer gRetryAt;
integer gWait;
integer gSkew;   // server clock minus ours
integer gSkewed; // the one clock retry is used up
integer gAgain;  // retries after LEASE_REQUIRED or PARTNER_NOT_PRESENT

integer gCheckAt;
integer gOkAt;     // last good check-in
integer gNewEpochs; // new epochs in a row

integer gBlankAt; // next "I am blank" call
integer gBlanks;
integer gClaimAt; // next claim
integer gLimitEnds; // the server wants no claims until then
string gBlankKey; // read once, so a frog who just got the key does not use it before he is taken
integer gDieAt;

list gKept;    // item object and time of a gift he did not need, in case KEEP was lost

tell(string text) { llMessageLinked(LINK_THIS, TO_FROG, text, NULL_KEY); }

help(string text)
{
    tell("HELP|" + text);
    llOwnerSay("Needs help: " + text);
}

// A JSON value, or "" if it is missing or null
string field(string body, string name)
{
    string value = llJsonGetValue(body, [name]);
    if (value == JSON_INVALID || value == JSON_NULL) return "";
    if (value == JSON_TRUE) return "1";
    if (value == JSON_FALSE) return "0";
    return value;
}

string saved(string name, integer at) { return llList2String(llParseStringKeepNulls(llLinksetDataRead(name), ["|"], []), at); }

// Grown up without a place in a home: he sleeps, and nobody can feed him
integer homeless() { return saved("sg.state", 2) == "adult" && llLinksetDataRead("sg.home") == ""; }

integer fromBowl(string kind, string code) { return kind == "meal" || (kind == "food" && code != "soup"); }

string sign(string secret, string path, string object, string owner, string body)
{
    return llHMAC(secret, "SPRIGLET1\n" + path + "\n" + object + "\n" + owner + "\n" + body, "sha256");
}

integer queued(string path) { return llListFindList(gQueue, [path]) >= 0; }

add(string path, string extra, string item) { gQueue += [path, extra, item]; }

addFirst(string path, string extra, string item) { gQueue = [path, extra, item] + gQueue; }

checkIn(integer first)
{
    gCheckAt = llGetUnixTime() + 1800; // the reply sets the real time
    if (gId == "") return;
    integer at = llListFindList(gQueue, ["/v1/check-in"]);
    if (first && gReq == NULL_KEY) // never push past a request that is in flight
    {
        if (at >= 0) gQueue = llDeleteSubList(gQueue, at, at + 2);
        addFirst("/v1/check-in", "", "");
    }
    else if (at < 0) add("/v1/check-in", "", "");
}

// Requests that were written down but never answered
resume()
{
    if (llLinksetDataRead("sg.free") != "")
    {
        if (!queued("/v1/release")) add("/v1/release", "request_id|" + llLinksetDataRead("sg.free"), "");
        return;
    }
    if (llLinksetDataRead("sg.breed") != "" && !queued("/v1/breed"))
        add("/v1/breed", "partner_id|" + saved("sg.breed", 1) + "|request_id|" + saved("sg.breed", 0)
            + "|ruleset_version|" + saved("sg.breed", 2), "");
    if (llLinksetDataRead("sg.gift") != "" && !queued("/v1/gift"))
        add("/v1/gift", "request_id|" + saved("sg.gift", 0) + "|kind|" + saved("sg.gift", 1)
            + "|item_code|" + saved("sg.gift", 2), saved("sg.gift", 3));
    if (llLinksetDataRead("sg.wear") != "" && !queued("/v1/wear"))
        add("/v1/wear", "request_id|" + saved("sg.wear", 0) + "|item_code|" + saved("sg.wear", 1), "");
}

// Writes a request down before it is sent. Never send what we cannot repeat
start(string name, string value)
{
    llLinksetDataWrite(name, value);
    if (llLinksetDataRead(name) == value) resume();
    else help("My memory is full");
}

startBind(string token)
{
    llLinksetDataWrite("sg.token", token);
    add("/v1/bind", "bind_token|" + token, "");
    tell("BINDING");
}

// Groups cannot own a Spriglet (D-010), and the server cannot see it
integer groupOwned()
{
    if (llList2Key(llGetObjectDetails(llGetKey(), [OBJECT_OWNER]), 0) != NULL_KEY)
    {
        gGroup = FALSE;
        return FALSE;
    }
    if (!gGroup)
    {
        gGroup = TRUE;
        tell("HELP|A group cannot own me");
        llSay(0, "A group cannot own a Spriglet. Please give me back to a resident.");
    }
    return TRUE;
}

failed()
{
    gReq = NULL_KEY;
    gWait *= 2;
    if (gWait < 30) gWait = 30;
    if (gWait > 1800) gWait = 1800;
    gRetryAt = llGetUnixTime() + gWait;
    if (gWait == 30 && llList2String(gQueue, 0) != "/v1/check-in")
        llOwnerSay("The Spriglet server does not answer. I keep trying, nothing is lost.");
}

send()
{
    string path = llList2String(gQueue, 0);
    integer known = path != "/v1/bind" && path != "/v1/claim";
    list fields;
    if (known) fields = ["animal_id", gId, "epoch", (integer)llLinksetDataRead("sg.epoch")];
    fields += ["region", llGetRegionName()];
    if (path != "/v1/bind") fields += ["sent_at", llGetUnixTime() + gSkew];
    string extra = llList2String(gQueue, 1);
    if (extra != "") fields += llParseStringKeepNulls(extra, ["|"], []);
    string body = llList2Json(JSON_OBJECT, fields);
    fields = [];

    list options = [HTTP_METHOD, "POST", HTTP_MIMETYPE, "application/json;charset=utf-8", HTTP_ACCEPT, "application/json",
        HTTP_BODY_MAXLENGTH, 4096, HTTP_VERBOSE_THROTTLE, FALSE];
    string secret = gBlankKey;
    if (known) secret = llLinksetDataRead("sg.key");
    if (path != "/v1/bind") options += [HTTP_CUSTOM_HEADER, "X-Spriglet-Signature",
        sign(secret, path, (string)llGetKey(), (string)llGetOwner(), body)];
    gSentAt = llGetUnixTime();
    gReq = llHTTPRequest(SERVER + path, options, body);
    if (gReq == NULL_KEY) failed(); // throttled
}

// Sends the first request if it may go now, then sets the one timer to whatever comes first.
// One request at a time and at most one a second stays well under 25 in 20 seconds.
pump()
{
    integer now = llGetUnixTime();
    if (gReq == NULL_KEY && gQueue != [] && !gHalt && now >= gRetryAt && now != gSentAt)
    {
        if (groupOwned()) gRetryAt = now + 300;
        else send();
    }

    integer due = now + 3600;
    if (gReq != NULL_KEY) due = gSentAt + 90;
    else if (gQueue != [] && !gHalt)
    {
        due = gRetryAt;
        if (due <= now) due = now + 1;
    }
    if (gId != "" && !gHalt && gCheckAt < due) due = gCheckAt;
    if (gBlankAt && gBlankAt < due) due = gBlankAt;
    if (gClaimAt && !gHalt && gClaimAt < due) due = gClaimAt;
    if (gDieAt) due = gDieAt;
    float wait = (float)(due - now);
    if (wait < 0.5) wait = 0.5;
    llSetTimerEvent(wait);
}

// Writes everything the other scripts show. FALSE if the reply must not be shown.
integer saveState(string body)
{
    string built = field(body, "manifest_version");
    if (built != MANIFEST)
    {
        help("I need an update to show my look");
        return FALSE;
    }
    list names = ["name", "sex", "stage", "next_stage_at", "trust", "trust_level", "hunger", "sick", "origin",
        "breeds_left", "cooldown_until", "matures_at", "wearing", "boost_until", "gifts_left"];
    list values;
    integer i;
    for (i = 0; i < 15; ++i) values += field(body, llList2String(names, i));
    values += llDumpList2String(llJson2List(field(body, "wardrobe")), ",");
    llLinksetDataWrite("sg.state", llDumpList2String(values, "|"));
    string look = field(body, "look");
    if (look != "") llLinksetDataWrite("sg.look", look);
    llLinksetDataWrite("sg.und", llDumpList2String(llJson2List(field(body, "undelivered")), "|"));
    llLinksetDataWrite("sg.parents", llDumpList2String(llJson2List(field(body, "parents")), " and "));
    if (llList2String(values, 0) != "") llSetObjectName(llList2String(values, 0));
    return TRUE;
}

bound(string body)
{
    string id = field(body, "animal_id");
    string secret = field(body, "animal_key");
    if (id == "" || secret == "")
    {
        help("The server's bind reply was incomplete");
        gHalt = TRUE;
        return;
    }
    llLinksetDataWrite("sg.key", secret);
    llLinksetDataWrite("sg.epoch", field(body, "epoch"));
    llLinksetDataWrite("sg.id", id); // last, because it is what makes a shell a frog
    if (llLinksetDataRead("sg.id") != id || llLinksetDataRead("sg.key") != secret)
    {
        help("I could not store my identity");
        gHalt = TRUE;
        return;
    }
    llLinksetDataDelete("sg.token");
    llLinksetDataDelete("sg.blank");
    llLinksetDataDelete("sg.demo");
    gId = id;
    gBlankKey = "";
    gBlankAt = gClaimAt = 0;
    saveState(body);
    checkIn(TRUE); // this completes the delivery
}

checkedIn(string body)
{
    integer now = llGetUnixTime();
    gOkAt = now;
    string epoch = field(body, "epoch");
    if (epoch != llLinksetDataRead("sg.epoch"))
    {
        llLinksetDataWrite("sg.epoch", epoch);
        ++gNewEpochs;
        if (gNewEpochs <= 3) checkIn(TRUE);
    }
    else gNewEpochs = 0;

    integer every = (integer)field(body, "next_check_in_s");
    if (every < 60) every = 1800;
    integer grows = (integer)field(body, "next_stage_at");
    if (grows)
    {
        grows = grows - (integer)field(body, "server_time") + 5;
        if (grows > 30 && grows < every) every = grows; // so a new stage shows on time
    }
    if (!queued("/v1/check-in")) gCheckAt = now + every;

    if (saveState(body)) tell("STATE");
    // The server counts hunger only between two check-ins. So he stays well while he sleeps without a home
    if (homeless() && gNewEpochs == 0) gCheckAt = now + 31536000;
    if (gNewEpochs == 0) resume();
}

// Puts new numbers from a reply into sg.state, at the places given
patch(string body, list names, list places)
{
    list now = llParseStringKeepNulls(llLinksetDataRead("sg.state"), ["|"], []);
    if (llGetListLength(now) != 16) return;
    integer i;
    for (i = 0; i < llGetListLength(names); ++i)
    {
        integer at = llList2Integer(places, i);
        if (llJsonValueType(body, [llList2String(names, i)]) != JSON_INVALID) now = llListReplaceList(now, [field(body, llList2String(names, i))], at, at);
    }
    llLinksetDataWrite("sg.state", llDumpList2String(now, "|"));
}

gifted(string body, string extra, string item)
{
    list sent = llParseStringKeepNulls(extra, ["|"], []);
    string id = llList2String(sent, 1);
    string kind = llList2String(sent, 3);
    string code = llList2String(sent, 5);
    string reason = field(body, "reason");
    if (reason == "HAVE_IT" || (kind == "treat" && reason == "DAILY_LIMIT")) // not used up
    {
        gKept = llList2List([item, llGetUnixTime()] + gKept, 0, 9);
        llRegionSayTo((key)item, SG_CH, "SG1|KEEP|" + code);
    }
    else
    {
        string mark = item;
        if (fromBowl(kind, code)) mark = id;
        llLinksetDataWrite("sg.done", llDumpList2String(llList2List(mark + llParseString2List(llLinksetDataRead("sg.done"), ["|"], []), 0, 5), "|"));
        if (fromBowl(kind, code)) llRegionSayTo((key)item, SG_CH, "SG1|ATE|" + id);
        else llRegionSayTo((key)item, SG_CH, "SG1|TAKEN|" + code);
    }
    llLinksetDataDelete("sg.gift");
    patch(body, ["trust", "trust_level", "hunger", "sick", "wearing", "boost_until", "gifts_left"], [4, 5, 6, 7, 12, 13, 14]);
    tell("GIFT|" + field(body, "counted") + "|" + kind + "|" + code + "|" + reason);
    if (kind == "wear") checkIn(FALSE); // his wardrobe has changed
}

// He is free. The object goes too, after the last hops
freed()
{
    llLinksetDataReset();
    gQueue = [];
    gId = "";
    gHalt = TRUE;
    gDieAt = llGetUnixTime() + 5;
    tell("FREED");
}

succeeded(string path, string extra, string item, string body)
{
    if (path == "/v1/check-in") checkedIn(body);
    else if (path == "/v1/bind" || path == "/v1/claim") bound(body);
    else
    {
        gAgain = 0;
        if (path == "/v1/gift") gifted(body, extra, item);
        else if (path == "/v1/wear")
        {
            llLinksetDataDelete("sg.wear");
            patch(body, ["trust", "trust_level", "wearing", "boost_until", "gifts_left"], [4, 5, 12, 13, 14]);
            tell("WORE|" + field(body, "counted") + "|" + field(body, "wearing"));
        }
        else if (path == "/v1/breed")
        {
            llLinksetDataDelete("sg.breed");
            tell("BRED|" + field(body, "child_name") + "|" + field(body, "child_sex"));
            checkIn(FALSE); // the child is now in undelivered
        }
        else if (path == "/v1/resend") tell("SENT");
        else if (path == "/v1/release") freed();
    }
}

// The request may never be sent again
forget(string path)
{
    gAgain = 0;
    if (path == "/v1/breed") llLinksetDataDelete("sg.breed");
    else if (path == "/v1/wear") llLinksetDataDelete("sg.wear");
    else if (path == "/v1/release") llLinksetDataDelete("sg.free");
    else if (path == "/v1/gift")
    {
        if (fromBowl(saved("sg.gift", 1), saved("sg.gift", 2))) llRegionSayTo((key)saved("sg.gift", 3), SG_CH, "SG1|KEEP|" + saved("sg.gift", 0));
        llLinksetDataDelete("sg.gift");
    }
    else if (path == "/v1/bind")
    {
        llLinksetDataDelete("sg.token");
        gBlanks = 0;
        gBlankAt = llGetUnixTime() + 15;
        if (gBlankKey != "") gClaimAt = gBlankAt + 5;
        tell("BLANK");
    }
}

refused(string path, string extra, string item, string body, string code)
{
    if (code == "CLOCK_SKEW" && !gSkewed)
    {
        gSkewed = TRUE;
        gSkew = (integer)field(body, "server_time") - llGetUnixTime();
        addFirst(path, extra, item);
        return;
    }
    if (code == "LEASE_REQUIRED" && path != "/v1/check-in" && gAgain < 3)
    {
        ++gAgain;
        addFirst(path, extra, item);
        checkIn(TRUE);
        return;
    }
    if (code == "PARTNER_NOT_PRESENT" && gAgain < 3)
    {
        ++gAgain;
        llSay(SG_CH, "SG1|PARTNER?"); // every frog that hears this checks in
        addFirst(path, extra, item);
        gRetryAt = llGetUnixTime() + 10;
        return;
    }
    if (code == "STALE_INSTANCE") // written requests are sent again after the next good check-in
    {
        if (path == "/v1/gift") forget(path);
        return;
    }
    if (code == "INSTANCE_REVOKED" && llLinksetDataRead("sg.free") != "") // the answer to his goodbye was lost
    {
        freed();
        return;
    }
    if (path == "/v1/claim" && (code == "NOTHING_PENDING" || code == "CLAIM_LIMIT"))
    {
        gClaimAt = 0; // no polling. A touch or a rez tries again
        integer wait = (integer)field(body, "retry_in_s");
        if (code == "CLAIM_LIMIT")
        {
            wait = (integer)field(body, "resets_at") - llGetUnixTime() - gSkew;
            gLimitEnds = llGetUnixTime() + wait;
        }
        if (wait > 0) gClaimAt = llGetUnixTime() + wait + 5;
        tell("WAITING");
        return;
    }

    forget(path);
    if (code == "INSTANCE_REVOKED")
    {
        gHalt = TRUE;
        tell("DEAD");
    }
    else if (code == "UNAUTHENTICATED" || code == "EPOCH_AHEAD")
    {
        gHalt = TRUE;
        help("The server does not know me (" + code + ")");
    }
    else if (code == "WRONG_GRID")
    {
        gHalt = TRUE;
        help("I belong to the other grid");
    }
    else if (code == "FROZEN") help("There may be two of me");
    else if (code == "BAD_REQUEST" || code == "NOT_FOUND")
    {
        if (path == "/v1/check-in" || path == "/v1/bind" || path == "/v1/claim") gHalt = TRUE;
        help("Script bug: " + code + " " + field(body, "field") + " at " + path);
    }
    else if (code == "NOT_TAME") tell("NO|" + code + "|" + llDumpList2String(llJson2List(field(body, "animal_ids")), "|"));
    else tell("NO|" + code + "|" + llDumpList2String(llJson2List(field(body, "reasons")), "|"));
}

// A gift lies near him, or his bowl has a meal. For a meal the bowl chose the request_id, so nothing is eaten twice
hearItem(key item, string kind, string code, string id)
{
    if (gId == "" || gHalt || code == "") return;
    string mark = item;
    integer bowl = fromBowl(kind, code);
    if (bowl) mark = id;
    integer kept = llListFindList(gKept, [(string)item]);
    if (llSubStringIndex(llLinksetDataRead("sg.done"), mark) >= 0)
    {
        if (bowl) llRegionSayTo(item, SG_CH, "SG1|ATE|" + id);
        else llRegionSayTo(item, SG_CH, "SG1|TAKEN|" + code);
    }
    // An item asks again within 20 seconds, so this covers two lost answers. Later it is a new try
    else if (kept >= 0 && llGetUnixTime() - llList2Integer(gKept, kept + 1) < 60) llRegionSayTo(item, SG_CH, "SG1|KEEP|" + code);
    // One gift at a time. The item or bowl asks again
    else if (llLinksetDataRead("sg.gift") != "") return;
    else if (kind == "meal" && (integer)saved("sg.state", 6) >= 50) llRegionSayTo(item, SG_CH, "SG1|KEEP|" + id); // another bowl was faster
    else if (saved("sg.state", 2) == "jelly" || homeless()) return;
    else start("sg.gift", llDumpList2String([id, kind, code, item], "|"));
}

startBreed(string partner)
{
    if (llLinksetDataRead("sg.breed") != "")
    {
        llOwnerSay("I am still waiting for the last answer.");
        return;
    }
    if (llGetUnixTime() - gOkAt > 60) checkIn(FALSE);
    start("sg.breed", llDumpList2String([llGenerateKey(), partner, RULES], "|"));
}

default
{
    state_entry()
    {
        gReq = NULL_KEY;
        gId = llLinksetDataRead("sg.id");
        if (llLinksetDataRead("sg.owner") != (string)llGetOwner())
        {
            llLinksetDataDelete("sg.gift"); // the last owner's gift and home
            llLinksetDataDelete("sg.home");
            llLinksetDataDelete("sg.near");
            llLinksetDataDelete("sg.in");
            llLinksetDataWrite("sg.owner", (string)llGetOwner());
        }
        llListen(SG_CH, "", NULL_KEY, "");
        llListen(CMD_CH, "", llGetOwner(), "");
        if (llSubStringIndex(SERVER, "example.invalid") >= 0)
        {
            gHalt = TRUE;
            llOwnerSay("The server address is not set, so I stay offline.");
        }
        else if (gId != "")
        {
            if (llLinksetDataRead("sg.free") != "") resume(); // before a check-in, which may find him gone
            checkIn(FALSE);
        }
        else
        {
            gBlankKey = llLinksetDataRead("sg.blank");
            if (gBlankKey != "") gClaimAt = llGetUnixTime() + 6; // an operator's token comes first
            string token = llLinksetDataRead("sg.token"); // a bind that never got its answer
            if (token != "") startBind(token);
            else gBlankAt = llGetUnixTime() + 2;
        }
        gRetryAt = llGetUnixTime() + 1 + (integer)llFrand(5.0); // not all frogs at once after a restart
        pump();
    }

    on_rez(integer start) { llResetScript(); }

    changed(integer change)
    {
        if (change & CHANGED_OWNER) llResetScript();
        if (change & (CHANGED_REGION | CHANGED_REGION_START | CHANGED_TELEPORT))
        {
            checkIn(FALSE);
            pump();
        }
    }

    link_message(integer sender, integer number, string text, key id)
    {
        if (number != TO_NET) return;
        list words = llParseStringKeepNulls(text, ["|"], []);
        string verb = llList2String(words, 0);
        if (gHalt)
        {
            llOwnerSay("I cannot reach the server like this. Take me and put me down again, or ask for help.");
            return;
        }
        if (verb == "CLAIM" && gId == "" && gBlankKey != "" && llGetUnixTime() > gLimitEnds) gClaimAt = llGetUnixTime() + 1;
        else if (gId == "") return;
        else if (verb == "BREED") startBreed(llList2String(words, 1));
        else if (verb == "SEND" && !queued("/v1/resend")) add("/v1/resend", "child_id|" + llList2String(words, 1), "");
        else if (verb == "WEAR" && llLinksetDataRead("sg.wear") == "") start("sg.wear", (string)llGenerateKey() + "|" + llList2String(words, 1));
        else if (verb == "FREE" && llLinksetDataRead("sg.free") == "") start("sg.free", (string)llGenerateKey());
        else if (verb == "CHECK" || (verb == "FRESH" && llGetUnixTime() - gOkAt > 60)) checkIn(FALSE);
        pump();
    }

    listen(integer channel, string name, key id, string message)
    {
        if (channel == CMD_CH)
        {
            string command = llToLower(llStringTrim(message, STRING_TRIM));
            if (command == "checkin")
            {
                checkIn(FALSE);
                pump();
            }
            return;
        }
        if (llGetSubString(message, 0, 3) != "SG1|") return;
        list words = llParseStringKeepNulls(message, ["|"], []);
        string verb = llList2String(words, 1);
        list details = llGetObjectDetails(id, [OBJECT_OWNER, OBJECT_CREATOR]);
        integer sameOwner = llList2Key(details, 0) == llGetOwner();
        integer sameMaker = llList2Key(details, 1) == llGetCreator();

        if (verb == "TOKEN") // from the post, typed in by the operator
        {
            if (!sameMaker || gId != "" || queued("/v1/bind") || queued("/v1/claim") || llList2String(words, 2) == "") return;
            gBlankAt = gClaimAt = 0;
            startBind(llList2String(words, 2));
        }
        else if (!sameOwner) return;
        else if (verb == "ITEM" && sameMaker && (llList2String(words, 2) == "treat" || llList2String(words, 2) == "wear" || llList2String(words, 3) == "soup"))
            hearItem(id, llList2String(words, 2), llList2String(words, 3), (string)llGenerateKey());
        else if (verb == "MEAL" && sameMaker && llStringLength(llList2String(words, 3)) == 36)
        {
            if (llList2String(words, 4) == "food") hearItem(id, "food", llList2String(words, 2), llList2String(words, 3)); // fed by hand
            else hearItem(id, "meal", llList2String(words, 2), llList2String(words, 3));
        }
        pump();
    }

    http_response(key id, integer status, list meta, string body)
    {
        if (id != gReq) return;
        gReq = NULL_KEY;
        string code = field(body, "code");
        integer good = field(body, "ok") == "1";
        // No answer, a server fault, or a page that is not ours: same request again later
        if (status == 499 || status >= 500 || (!good && code == "")) failed();
        else
        {
            string path = llList2String(gQueue, 0);
            string extra = llList2String(gQueue, 1);
            string item = llList2String(gQueue, 2);
            gQueue = llDeleteSubList(gQueue, 0, 2);
            gWait = 0;
            gRetryAt = 0;
            if (good)
            {
                gSkewed = FALSE;
                succeeded(path, extra, item, body);
            }
            else refused(path, extra, item, body, code);
        }
        body = "";
        pump();
    }

    timer()
    {
        integer now = llGetUnixTime();
        if (gDieAt && now >= gDieAt) llDie(); // does nothing while he is worn
        if (gReq != NULL_KEY && now >= gSentAt + 90) failed(); // the reply got lost in a restart
        if (gBlankAt && now >= gBlankAt)
        {
            if (!groupOwned()) llRegionSay(SG_CH, "SG1|BLANK");
            ++gBlanks;
            gBlankAt = now + 15;
            if (gBlanks > 20) gBlankAt = now + 120;
        }
        if (gClaimAt && now >= gClaimAt && !gHalt)
        {
            gClaimAt = 0;
            if (!queued("/v1/bind") && !queued("/v1/claim")) add("/v1/claim", "", "");
        }
        if (gId != "" && !gHalt && now >= gCheckAt) checkIn(FALSE);
        pump();
    }
}
