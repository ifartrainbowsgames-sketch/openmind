// Spriglet Gate 0 probe, version 1. Put it in a separate box, so measuring never changes the creature's cost.
// Commands: owner only, on channel 7705. Say "/7705 pet1" with an object's exact name, or use its key.
// A name finds up to 16 objects within 20 m.

integer CHANNEL = 7705;

string gName;

measure(key target)
{
    list seen = llGetObjectDetails(target, [OBJECT_NAME, OBJECT_PRIM_EQUIVALENCE, OBJECT_STREAMING_COST,
        OBJECT_PHYSICS_COST, OBJECT_SERVER_COST, OBJECT_TOTAL_SCRIPT_COUNT, OBJECT_SCRIPT_TIME]);
    if (seen == [])
    {
        llOwnerSay("No object in this region has the key " + (string)target);
        return;
    }
    llOwnerSay(llList2String(seen, 0) + " " + (string)target
        + "\nLand impact: " + llList2String(seen, 1)
        + "\nDownload: " + llList2String(seen, 2)
        + ", physics: " + llList2String(seen, 3)
        + ", server: " + llList2String(seen, 4)
        + "\nScripts: " + llList2String(seen, 5)
        + ", script time: " + (string)(llList2Float(seen, 6) * 1000.0) + " ms, averaged over up to 30 minutes");
}

default
{
    state_entry()
    {
        llListen(CHANNEL, "", llGetOwner(), "");
        llOwnerSay("Gate 0 probe 1 is ready on channel " + (string)CHANNEL + ".");
    }

    on_rez(integer start)
    {
        llResetScript();
    }

    changed(integer change)
    {
        if (change & CHANGED_OWNER) llResetScript();
    }

    listen(integer channel, string name, key id, string message)
    {
        gName = llStringTrim(message, STRING_TRIM);
        if ((key)gName) measure((key)gName);
        else if (gName != "") llSensor(gName, NULL_KEY, ACTIVE | PASSIVE, 20.0, PI);
    }

    sensor(integer count)
    {
        integer i;
        for (i = 0; i < count; ++i) measure(llDetectedKey(i));
    }

    no_sensor()
    {
        llOwnerSay("Nothing named \"" + gName + "\" within 20 m. The name must match exactly.");
    }
}
