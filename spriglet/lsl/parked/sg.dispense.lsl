// PARKED. Replaced by alpha/sg.post.lsl (D-026).
// Spriglet pre-alpha, sg.dispense: gives out blank frogs. Root link.
// Contents: this script and one blank frog, which the next owner can neither copy nor modify.
// It never contacts the server. An operator can type in a bind token, for example for a founder.
// Tokens stay in memory only, so a reset forgets them.

integer SG_CH = -7340217;
integer PAUSE = 60; // seconds between two frogs for one person

string gBlank;
list gGiven;  // avatar, time
list gTokens; // token, owner it is for, shell that got it or "", time it was sent
integer gMenuCh;
integer gListen;

integer ready()
{
    gBlank = llGetInventoryName(INVENTORY_OBJECT, 0);
    if (gBlank == "")
    {
        llSetText("Out of frogs", <1.0, 1.0, 1.0>, 1.0);
        return FALSE;
    }
    if (llGetInventoryPermMask(gBlank, MASK_NEXT) & (PERM_COPY | PERM_MODIFY))
        llOwnerSay("Stop: the next owner of \"" + gBlank + "\" may copy or modify it. Turn both off before anybody gets one.");
    if (!(llGetInventoryPermMask(gBlank, MASK_OWNER) & PERM_COPY))
        llOwnerSay("I need a blank frog that you can copy, or I run out after one.");
    llSetText("Blank Spriglets\nTouch for one", <1.0, 1.0, 1.0>, 1.0);
    return TRUE;
}

give(key who)
{
    integer now = llGetUnixTime();
    integer at = llListFindList(gGiven, [who]);
    if (at >= 0)
    {
        if (now - llList2Integer(gGiven, at + 1) < PAUSE)
        {
            llRegionSayTo(who, 0, "You just got one. Please look in your inventory first.");
            return;
        }
        gGiven = llDeleteSubList(gGiven, at, at + 1);
    }
    gGiven = llList2List([who, now] + gGiven, 0, 59);
    llRegionSayTo(who, 0, "Here is a blank frog. Choose Baby on a parent, then put this one down nearby.");
    llGiveInventory(who, gBlank);
}

stopListening()
{
    if (gListen) llListenRemove(gListen);
    gListen = 0;
    llSetTimerEvent(0.0);
}

startListening()
{
    stopListening();
    gMenuCh = -10000 - (integer)llFrand(2000000000.0);
    gListen = llListen(gMenuCh, "", llGetOwner(), "");
    llSetTimerEvent(120.0);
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
    llOwnerSay("Ready. The next blank frog of secondlife:///app/agent/" + (string)owner + "/about in this region gets it.");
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

default
{
    state_entry()
    {
        ready();
        llListen(SG_CH, "", NULL_KEY, "SG1|BLANK");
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
                startListening();
                llDialog(who, "\nTokens waiting: " + (string)(llGetListLength(gTokens) / 4), ["Blank frog", "Enter token"], gMenuCh);
            }
            else if (gBlank != "") give(who);
        }
    }

    listen(integer channel, string name, key id, string message)
    {
        if (channel == SG_CH) hearBlank(id);
        else if (message == "Blank frog")
        {
            stopListening();
            if (gBlank != "") give(id);
        }
        else if (message == "Enter token")
        {
            startListening();
            llTextBox(id, "\nPaste the bind token. For somebody else's frog add a space and the owner's UUID.", gMenuCh);
        }
        else
        {
            stopListening();
            addToken(message);
        }
    }

    timer() { stopListening(); }
}
