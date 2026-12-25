// Spriglet pre-alpha, sg.item: a caught bug, soup, clothes or a jar. The only script in the object.
// The object description says what it is: treat|cricket, food|soup, wear|ducky_hat, jar|cricket|20
// Put down, it looks for the nearest frog of its owner, a jar for the nearest bowl, and offers itself.
// It disappears when it is used up. What he has already, or what does not fit in the bowl, stays.

integer SG_CH = -7340217;
float REACH = 10.0; // meters

string gKind;
string gCode;
string gCount; // meals in a jar
key gFrog;
float gNearest;
integer gLooking; // collecting answers
integer gTries;

look()
{
    gFrog = NULL_KEY;
    gNearest = REACH;
    gLooking = TRUE;
    // Everyone in earshot answers this. Offering at once would feed them all
    if (gKind == "jar") llSay(SG_CH, "SG1|BOWL?");
    else llSay(SG_CH, "SG1|PARTNER?");
    llSetTimerEvent(2.0);
}

offer()
{
    if (gKind == "jar") llRegionSayTo(gFrog, SG_CH, "SG1|JAR|" + gCode + "|" + gCount);
    else llRegionSayTo(gFrog, SG_CH, "SG1|ITEM|" + gKind + "|" + gCode);
    // He takes one gift at a time and the server may be slow. Not all gifts ask again at once
    llSetTimerEvent(8.0 + llFrand(12.0));
}

start()
{
    gTries = 0;
    llSetText("", ZERO_VECTOR, 0.0);
    look();
}

default
{
    state_entry()
    {
        list words = llParseString2List(llGetObjectDesc(), ["|"], []);
        gKind = llStringTrim(llList2String(words, 0), STRING_TRIM);
        gCode = llStringTrim(llList2String(words, 1), STRING_TRIM);
        gCount = (string)((integer)llList2String(words, 2));
        if (((gKind != "food" || gCode != "soup") && gKind != "treat" && gKind != "wear" && (gKind != "jar" || (integer)gCount < 1)) || gCode == "" || llStringLength(gCode) > 32 || gCode != llToLower(gCode)
            || llSubStringIndex(gCode, " ") >= 0 || llSubStringIndex(gCode, "-") >= 0)
        {
            gCode = "";
            llOwnerSay("Set my description to treat|cricket, food|soup, wear|ducky_hat or jar|cricket|20, then reset me.");
            return;
        }
        llListen(SG_CH, "", NULL_KEY, "");
        start();
    }

    on_rez(integer started) { llResetScript(); }

    changed(integer change)
    {
        if (change & CHANGED_OWNER) llResetScript();
    }

    touch_start(integer count)
    {
        if (llDetectedKey(0) == llGetOwner() && gCode != "") start();
    }

    listen(integer channel, string name, key id, string message)
    {
        list details = llGetObjectDetails(id, [OBJECT_OWNER, OBJECT_CREATOR, OBJECT_POS]);
        if (llList2Key(details, 0) != llGetOwner() || llList2Key(details, 1) != llGetCreator()) return;
        if (gLooking && (message == "SG1|BOWL" || (llSubStringIndex(message, "SG1|PARTNER|") == 0 && llSubStringIndex(message, "|asleep") < 0)))
        {
            float far = llVecDist(llGetPos(), llList2Vector(details, 2));
            if (far < gNearest)
            {
                gNearest = far;
                gFrog = id;
            }
        }
        else if (id == gFrog && message == "SG1|TAKEN|" + gCode) llDie();
        else if (id == gFrog && message == "SG1|KEEP|" + gCode)
        {
            llSetTimerEvent(0.0);
            if (gKind == "jar") llSetText("The bowl has no room for me.\nTouch to try again", <1.0, 1.0, 1.0>, 1.0);
            else if (gKind == "treat") llSetText("He had enough treats today.\nTouch me tomorrow", <1.0, 1.0, 1.0>, 1.0);
            else llSetText("He already has this.\nTouch to try again", <1.0, 1.0, 1.0>, 1.0);
        }
    }

    timer()
    {
        if (gLooking)
        {
            gLooking = FALSE;
            if (gFrog != NULL_KEY)
            {
                offer();
                return;
            }
        }
        ++gTries;
        if (gTries < 15)
        {
            if (gFrog == NULL_KEY || llGetListLength(llGetObjectDetails(gFrog, [OBJECT_POS])) == 0) look();
            else offer();
        }
        else
        {
            llSetTimerEvent(0.0);
            if (gKind == "jar") llSetText("I found no bowl.\nTouch to try again", <1.0, 1.0, 1.0>, 1.0);
            else llSetText("No frog took me. Is one awake?\nTouch to try again", <1.0, 1.0, 1.0>, 1.0);
        }
    }
}
