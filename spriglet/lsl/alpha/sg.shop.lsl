// Spriglet pre-alpha, sg.shop: the Coin shop. Touch, Home, Food or Clothes, choose. Root link.
// It takes only frog coins, a number at the server. There is no money event here and there never may be: everything in this game is free.
// The server takes the coins, and gives the first home for nothing. This script hands the object over.
// Contents: this script and one object for each thing, named by its item code: Spriglet jar worm for jar_worm. THINGS has them all.
// The queue and the hand-over are the same text as in sg.claw. Change both.

string SERVER = "https://example.invalid"; // no slash at the end. The only place to change it

// ==== SETTINGS. The prices come from the server ====
// item code, menu, button, what the menu says
list THINGS = [
    "home", "Home", "Get a home", "Home with two places, 20 cricket meals and the worm stick",
    "jar_cricket", "Food", "Crickets", "Jar of crickets, 20 meals",
    "jar_worm", "Food", "Worms", "Jar of worms, 20 meals",
    "soup", "Food", "Worm soup", "Worm soup, makes him well again",
    "strawberry_hat", "Clothes", "Strawberry", "Strawberry hat",
    "garden_hat", "Clothes", "Garden", "Garden hat",
    "propeller_cap", "Clothes", "Propeller", "Propeller cap, he hops more",
    "ducky_hat", "Clothes", "Ducky", "Ducky hat, full for 5 days",
    "wizard_hat", "Clothes", "Wizard", "Little wizard, 4 gifts a day count",
    "sheriff_hat", "Clothes", "Sheriff", "Sheriff hat, 5 days between babies"];
string STICK = "Spriglet worm stick"; // free for everybody who has had the first home
integer MENU = 180; // seconds a menu stays open
// ==== END ====

vector WHITE = <1.0, 1.0, 1.0>;

// Linkset data: spot.id, spot.key, spot.token until the bind answered, and
// shop.p.<avatar> = request_id|item_code, of a purchase the server has not answered

string gId;
integer gHalt;
integer gGroup;
list gGuests; // avatar, coins, until when the menu is open, first home still free, prices as JSON

list gQueue; // path, extra fields as name|value|..., avatar. The first entry is the one in flight
key gReq;
integer gSentAt;
integer gRetryAt;
integer gWait;
integer gSkew;
integer gSkewed;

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
    string text = "Coin shop\nYour first home is free\nFood and clothes for frog coins. Touch me";
    if (gHalt) text = "The Coin shop is closed";
    else if (gId == "") text = "The Coin shop is not open yet";
    llSetText(text, WHITE, 1.0);
}

// ---- Server

add(string path, string extra, key avatar) { gQueue += [path, extra, avatar]; }

// Groups cannot own a Spriglet or a Coin shop (D-010), and the server cannot see it
integer groupOwned()
{
    if (llList2Key(llGetObjectDetails(llGetKey(), [OBJECT_OWNER]), 0) != NULL_KEY)
    {
        gGroup = FALSE;
        return FALSE;
    }
    if (!gGroup) llSay(0, "A group cannot own a Coin shop.");
    gGroup = TRUE;
    return TRUE;
}

addPurchase(key avatar)
{
    integer i;
    for (i = 0; i < llGetListLength(gQueue); i += 3)
        if (llList2String(gQueue, i) == "/v1/shop/buy" && llList2Key(gQueue, i + 2) == avatar) return;
    list open = llParseString2List(llLinksetDataRead("shop.p." + (string)avatar), ["|"], []);
    add("/v1/shop/buy", "avatar_id|" + (string)avatar + "|request_id|" + llList2String(open, 0) + "|item_code|" + llList2String(open, 1), avatar);
}

// No answer. A purchase is repeated with the same request_id until the server answers, so it is paid once and handed over once.
failed()
{
    gReq = NULL_KEY;
    if (gWait == 0 && llList2String(gQueue, 0) == "/v1/shop/buy")
        tell(llList2Key(gQueue, 2), "The Coin shop needs a moment. It comes to your inventory by itself.");
    gWait *= 2;
    if (gWait < 30) gWait = 30;
    if (gWait > 1800) gWait = 1800;
    gRetryAt = llGetUnixTime() + gWait;

    // Nobody waits minutes for a menu
    integer i;
    for (i = llGetListLength(gQueue) - 3; i >= 0; i -= 3)
    {
        if (llList2String(gQueue, i) == "/v1/shop/quota")
        {
            tell(llList2Key(gQueue, i + 2), "The Coin shop is dreaming. Please try again in a few minutes.");
            gQueue = llDeleteSubList(gQueue, i, i + 2);
        }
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

// One request at a time and at most one a second
pump()
{
    integer now = llGetUnixTime();
    if (gReq == NULL_KEY && gQueue != [] && !gHalt && now >= gRetryAt && now != gSentAt)
    {
        if (groupOwned()) gRetryAt = now + 300;
        else send();
    }
    float wait;
    if (gGuests != []) wait = 30.0;
    if (gQueue != [] && !gHalt)
    {
        wait = (float)(gRetryAt - now);
        if (gReq != NULL_KEY) wait = (float)(gSentAt + 90 - now);
        if (wait < 1.5) wait = 1.5;
    }
    llSetTimerEvent(wait);
}

// ---- The shop

// The menu of a guest. Without a name it is the first one
openMenu(key who, string menu)
{
    integer at = llListFindList(gGuests, [who]);
    if (at < 0) return;
    if (!gListen)
    {
        gMenuCh = -10000 - (integer)llFrand(2000000000.0);
        gListen = llListen(gMenuCh, "", NULL_KEY, "");
    }
    gGuests = llListReplaceList(gGuests, [llGetUnixTime() + MENU], at + 2, at + 2);
    integer first = llList2Integer(gGuests, at + 3);
    string text = "\nYou have " + (string)llList2Integer(gGuests, at + 1) + " frog coins.\n";
    list buttons = ["Home", "Food", "Clothes"];
    if (menu == "")
    {
        if (first) text += "Your first home is free. ";
        text += "Coins bite at the frog spots.";
    }
    else
    {
        buttons = ["Back"];
        integer i;
        for (i = 0; i < llGetListLength(THINGS); i += 4)
        {
            if (llList2String(THINGS, i + 1) == menu)
            {
                string price = field(llList2String(gGuests, at + 4), llList2String(THINGS, i));
                if (price == "0") price = "free";
                else price += " coins";
                text += "\n" + llList2String(THINGS, i + 3) + ": " + price;
                buttons += llList2String(THINGS, i + 2);
            }
        }
        if (menu == "Home" && !first)
        {
            text += "\nA new worm stick: free";
            buttons += "Worm stick";
        }
    }
    llDialog(who, text, buttons, gMenuCh);
}

forget(key who)
{
    integer at = llListFindList(gGuests, [who]);
    if (at >= 0) gGuests = llDeleteSubList(gGuests, at, at + 4);
}

welcome(key who, string body)
{
    forget(who);
    if (llGetListLength(gGuests) > 45) gGuests = llDeleteSubList(gGuests, 0, 4); // ten guests
    gGuests += [who, (integer)field(body, "coins"), 0, field(body, "free_home") == "1", field(body, "prices")];
    openMenu(who, "");
}

giveStick(key who)
{
    if (llList2Integer(gGuests, llListFindList(gGuests, [who]) + 3)) return; // the first home brings one
    if (llGetInventoryType(STICK) != INVENTORY_OBJECT)
    {
        llOwnerSay("Missing: " + STICK);
        tell(who, "I have no worm sticks right now. I told my owner.");
        return;
    }
    tell(who, "A new worm stick is in your inventory. Wear it and touch a frog spot.");
    llGiveInventory(who, STICK);
}

// Writes a request down before it is sent. FALSE if it cannot be stored: never send what we cannot repeat
integer noted(string record, string value)
{
    llLinksetDataWrite(record, value);
    return llLinksetDataRead(record) == value;
}

buy(key who, integer thing)
{
    string record = "shop.p." + (string)who;
    string code = llList2String(THINGS, thing);
    if (llLinksetDataRead(record) != "")
    {
        tell(who, "What you chose last is still on its way to your inventory.");
        addPurchase(who); // does nothing if it is waiting already
    }
    else if (llGetInventoryType(named(code)) != INVENTORY_OBJECT)
    {
        llOwnerSay("Missing: " + named(code));
        tell(who, "That is sold out right now. No coins were taken.");
    }
    else if (noted(record, (string)llGenerateKey() + "|" + code))
    {
        addPurchase(who);
        if (gRetryAt > llGetUnixTime()) tell(who, "The Coin shop needs a moment. It comes to your inventory by itself.");
    }
    else
    {
        llLinksetDataDelete(record);
        tell(who, "The Coin shop is full of notes. No coins were taken. Please tell its owner.");
    }
}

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

bought(string body, key avatar)
{
    string code = field(body, "item_code");
    string coins = field(body, "coins");
    integer at = llListFindList(gGuests, [avatar]);
    if (at >= 0) gGuests = llListReplaceList(gGuests, [(integer)coins], at + 1, at + 1);
    string text = "Here you are! It is in your inventory. Put it down near your frog.";
    if (code == "home")
    {
        forget(avatar); // the next one has another price, so he has to touch the shop again
        text = "Here is your home! It is in your inventory. Put it down and touch it, it has a worm stick for you.";
    }
    hand("shop.p." + (string)avatar, avatar, code, text + " Coins left: " + coins + ".");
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
    if (path == "/v1/shop/buy") llLinksetDataDelete("shop.p." + (string)avatar);
    else if (path == "/v1/spot/bind") llLinksetDataDelete("spot.token");

    if (code == "NO_COINS") tell(avatar, "You have " + field(body, "coins") + " coins and need " + field(body, "price") + ". Nothing was taken.");
    else
    {
        if (code == "SPOT_INACTIVE" || code == "UNAUTHENTICATED" || code == "WRONG_GRID" || code == "OWNER_MISMATCH") gHalt = TRUE;
        llOwnerSay("The server refused " + path + ": " + code + " " + field(body, "field"));
        if (avatar != NULL_KEY) tell(avatar, "The Coin shop has a problem and told its owner. No coins were taken.");
    }
    sign();
}

// Checks the contents, and asks again about purchases that were never answered or could not be handed over
setup()
{
    checkContents(llList2ListStrided(THINGS, 0, -1, 4));
    if (llGetInventoryType(STICK) != INVENTORY_OBJECT) llOwnerSay("Missing: " + STICK);
    if (gId == "") return;
    list open = llLinksetDataFindKeys("^shop\\.p\\.", 0, 20);
    integer i;
    for (i = 0; i < llGetListLength(open); ++i) addPurchase((key)llGetSubString(llList2String(open, i), 7, -1));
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
            llOwnerSay("The server address is not set, so the Coin shop stays closed.");
        }
        setup();
        string token = llLinksetDataRead("spot.token");
        if (token != "" && gId == "") add("/v1/spot/bind", "bind_token|" + token, NULL_KEY);
        sign();
        pump();
    }

    on_rez(integer start) { llResetScript(); }

    changed(integer change)
    {
        if (change & CHANGED_OWNER) llResetScript();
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
                llTextBox(who, "\nPaste the bind token of this Coin shop.", gMenuCh);
            }
            else if (gId == "" || gHalt) tell(who, "The Coin shop is closed right now.");
            else if (llLinksetDataRead("shop.p." + (string)who) != "")
            {
                tell(who, "What you chose last is still on its way to your inventory.");
                addPurchase(who); // does nothing if it is waiting already
            }
            else if (gRetryAt > llGetUnixTime()) tell(who, "The Coin shop is dreaming. Please try again in a few minutes.");
            else if (llListFindList(gQueue, ["/v1/shop/quota", "avatar_id|" + (string)who, who]) < 0) add("/v1/shop/quota", "avatar_id|" + (string)who, who);
        }
        pump();
    }

    listen(integer channel, string name, key id, string message)
    {
        if (gId == "")
        {
            // The operator's text box
            llListenRemove(gListen);
            gListen = 0;
            string token = llStringTrim(message, STRING_TRIM);
            if (token == "" || llSubStringIndex(token, "|") >= 0 || gQueue != []) return;
            llLinksetDataWrite("spot.token", token);
            add("/v1/spot/bind", "bind_token|" + token, NULL_KEY);
        }
        else if (gHalt || llListFindList(gGuests, [id]) < 0) return;
        else if (message == "Back") openMenu(id, "");
        else if (message == "Home" || message == "Food" || message == "Clothes") openMenu(id, message);
        else if (message == "Worm stick") giveStick(id);
        else
        {
            integer at = llListFindList(THINGS, [message]);
            if (at % 4 == 2) buy(id, at - 2);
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
            gQueue = llDeleteSubList(gQueue, 0, 2);
            gWait = 0;
            gRetryAt = 0;
            if (!good) refused(path, extra, avatar, body, code);
            else
            {
                gSkewed = FALSE;
                if (path == "/v1/shop/buy") bought(body, avatar);
                else if (path == "/v1/spot/bind") opened(body);
                else welcome(avatar, body);
            }
        }
        body = "";
        pump();
    }

    timer()
    {
        integer now = llGetUnixTime();
        if (gReq != NULL_KEY && now >= gSentAt + 90) failed(); // the reply got lost in a restart
        integer i;
        for (i = llGetListLength(gGuests) - 5; i >= 0; i -= 5)
            if (now >= llList2Integer(gGuests, i + 2)) gGuests = llDeleteSubList(gGuests, i, i + 4);
        if (gGuests == [] && gListen && gId != "")
        {
            llListenRemove(gListen);
            gListen = 0;
        }
        pump();
    }
}
