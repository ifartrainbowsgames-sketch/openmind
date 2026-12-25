// Spriglet Gate 0 creature, version 1. The only script in the pet. Put it in the root (the body).
// Commands: owner only, on channel 7704. Say "/7704 idle a", or "/7704 pet1 idle a" to reach one creature by name.
// Behavior and numbers come from docs/spriglet/gate-0-spike.md, sections 3.5 and 3.6.

integer CHANNEL = 7704;
vector REST_SIZE = <0.40, 0.46, 0.45>; // D-011. Never read it from the object, which may be mid-squash
float ROCK = 1.0;                      // idle A strength. If nobody can see it, raise it once, to 2.0 at most

// What the next timer event does
integer STILL = 0;
integer READY = 1;
integer CROUCHED = 2;
integer FLYING = 3;
integer SQUASHED = 4;
integer STRETCHED = 5;
integer WAITING = 6;
integer BREATHING = 7;
integer CYCLING = 8;
integer gNext;

key gMe;
integer gEyes; // link numbers
integer gCrest;
integer gTail;
list gLook; // eye, crest and tail face, then the accessory face or 0

vector gHome;
rotation gHomeRot;
vector gPos; // where the pet stands. Only a landing or going home changes it
rotation gRot;

string gIdle = "a"; // "a", "b" or "" for resting
integer gBreath;
integer gCombo = -1; // 0 to 27 during a cycle

integer gHops; // still to do. -1 means until told to stop
integer gTurns;
float gEvery; // seconds from one hop to the next, or 0

float gSince; // start of the numbers in the report
integer gPoses;
integer gHopped;
integer gSkipped;
float gHopStart;
float gHopTime;
float gWorstMiss;

integer linkNamed(string name)
{
    integer i;
    for (i = llGetNumberOfPrims(); i > 1; --i)
    {
        if (llGetLinkName(i) == name) return i;
    }
    return 0;
}

// Reports anything that would spoil the test. Only a missing link stops the script.
integer partsFound()
{
    list names = ["the root", "spriglet_eyes", "spriglet_crest", "spriglet_tail"];
    list faces = [2, 4, 7, 4];
    gEyes = linkNamed("spriglet_eyes");
    gCrest = linkNamed("spriglet_crest");
    gTail = linkNamed("spriglet_tail");
    list links = [LINK_ROOT, gEyes, gCrest, gTail];
    integer found = TRUE;
    integer i;
    for (i = 0; i < 4; ++i)
    {
        string part = llList2String(names, i);
        integer link = llList2Integer(links, i);
        if (link == 0)
        {
            llOwnerSay("Missing link: " + part);
            found = FALSE;
        }
        else
        {
            integer sides = llGetLinkNumberOfSides(link);
            if (sides != llList2Integer(faces, i))
                llOwnerSay("Wrong mesh: " + part + " has " + (string)sides + " faces, not " + llList2String(faces, i));
            integer shape = PRIM_PHYSICS_SHAPE_NONE;
            if (link == LINK_ROOT) shape = PRIM_PHYSICS_SHAPE_CONVEX;
            if (llList2Integer(llGetLinkPrimitiveParams(link, [PRIM_PHYSICS_SHAPE_TYPE]), 0) != shape)
                llOwnerSay("Wrong physics shape on " + part + ". The root needs Convex Hull and the other links None.");
        }
    }
    return found;
}

integer selected()
{
    return llList2Integer(llGetObjectDetails(llGetKey(), [OBJECT_SELECT_COUNT]), 0) > 0;
}

// Parameters that show one face of a link and hide the rest, keeping every tint.
list showOnly(integer link, integer face)
{
    list tints = llGetLinkPrimitiveParams(link, [PRIM_COLOR, ALL_SIDES]); // color, alpha, color, alpha...
    list params = [PRIM_LINK_TARGET, link];
    integer i;
    for (i = llGetListLength(tints) / 2 - 1; i >= 0; --i)
        params += [PRIM_COLOR, i, llList2Vector(tints, i * 2), (float)(i == face)];
    return params;
}

show(list look)
{
    integer crest = llList2Integer(look, 1);
    if (llList2Integer(look, 3)) crest = llList2Integer(look, 3); // an accessory replaces the crest
    llSetLinkPrimitiveParamsFast(LINK_ROOT, showOnly(LINK_ROOT, 0) + showOnly(gEyes, llList2Integer(look, 0))
        + showOnly(gCrest, crest) + showOnly(gTail, llList2Integer(look, 2)));
}

// Sending the same values again does not restart the animation, so this is safe to repeat.
blink(integer face, integer on)
{
    if (on) llSetLinkTextureAnim(gEyes, ANIM_ON | LOOP, face, 8, 4, 0.0, 32.0, 4.0);
    // The texture is a sheet of 32 frames, so still eyes are an animation of frame 0 alone
    else llSetLinkTextureAnim(gEyes, ANIM_ON, face, 8, 4, 0.0, 1.0, 4.0);
}

// One batched call for all four links. The vertical shift keeps the feet on the floor.
pose(float wide, float tall)
{
    vector size = <REST_SIZE.x * wide, REST_SIZE.y * wide, REST_SIZE.z * tall>;
    llSetLinkPrimitiveParamsFast(LINK_ROOT, [
        PRIM_POSITION, gPos + <0.0, 0.0, 0.5 * REST_SIZE.z * (tall - 1.0)>, PRIM_ROTATION, gRot, PRIM_SIZE, size,
        PRIM_LINK_TARGET, gEyes, PRIM_SIZE, size,
        PRIM_LINK_TARGET, gCrest, PRIM_SIZE, size,
        PRIM_LINK_TARGET, gTail, PRIM_SIZE, size]);
    ++gPoses;
}

rock()
{
    list height = [0.44, 1.50, 2.56, 3.00, 2.56, 1.50, 0.44, 0.0];  // millimeters above rest
    list pitch = [0.71, 1.00, 0.71, 0.0, -0.71, -1.00, -0.71, 0.0]; // degrees, nose up
    list frames;
    float wasHeight;
    float wasPitch;
    integer i;
    for (i = 0; i < 8; ++i)
    {
        float nowHeight = ROCK * 0.001 * llList2Float(height, i);
        float nowPitch = ROCK * DEG_TO_RAD * llList2Float(pitch, i);
        // Keyframes are steps, not totals. A positive turn about Y puts the nose down
        frames += [<0.0, 0.0, nowHeight - wasHeight>, llEuler2Rot(<0.0, wasPitch - nowPitch, 0.0>), 28.0 / 45.0];
        wasHeight = nowHeight;
        wasPitch = nowPitch;
    }
    llSetKeyframedMotion(frames, [KFM_MODE, KFM_LOOP]);
}

breathe()
{
    float tall = llList2Float([1.010, 1.020, 1.025, 1.012, 1.0], gBreath);
    pose(0.5 + 0.5 * tall, tall);
    ++gBreath;
    if (gBreath < 5) llSetTimerEvent(0.2);
    else
    {
        gBreath = 0;
        llSetTimerEvent(5.2);
    }
}

crouch()
{
    if (selected()) // motion stays paused while someone edits the pet
    {
        gNext = WAITING;
        llSetTimerEvent(1.0);
        return;
    }
    gHopStart = llGetTime();
    pose(1.06, 0.90);
    gNext = CROUCHED;
    llSetTimerEvent(0.15);
}

leap()
{
    float time = 7.0 / 45.0;
    rotation up = llEuler2Rot(<0.0, -8.0 * DEG_TO_RAD, 0.0>);
    rotation down = llEuler2Rot(<0.0, 8.0 * DEG_TO_RAD, 0.0>);
    pose(1.0, 1.0);
    // Steps use region axes, so turn them to the pet's heading
    llSetKeyframedMotion([
        <0.0625, 0.0, 0.075> * gRot, up, time,
        <0.0625, 0.0, 0.025> * gRot, down, time,
        <0.0625, 0.0, -0.025> * gRot, down, time,
        <0.0625, 0.0, -0.075> * gRot, up, time], []);
    gNext = FLYING;
    llSetTimerEvent(29.0 / 45.0); // one frame longer than the arc, so its end is not cut off
}

land()
{
    vector target = gPos + <0.25, 0.0, 0.0> * gRot;
    float miss = llVecDist(llGetPos(), target);
    if (selected()) ++gSkipped; // the arc was paused, so its miss means nothing
    else if (miss > gWorstMiss) gWorstMiss = miss;
    llSetKeyframedMotion([], []);
    gPos = target;
    pose(1.08, 0.86);
    gNext = SQUASHED;
    llSetTimerEvent(0.1);
}

nextCombo()
{
    list look = [gCombo / 9, gCombo / 3 % 3, gCombo % 3, 0];
    show(look);
    blink(llList2Integer(look, 0), TRUE);
    ++gCombo;
    llOwnerSay((string)gCombo + " of 27: trait " + llDumpList2String(llList2List(look, 0, 2), " "));
}

// The pet is standing at rest. Start whatever comes next.
carryOn()
{
    llSetTimerEvent(0.0);
    gNext = STILL;
    if (gCombo >= 0)
    {
        gNext = CYCLING;
        llSetTimerEvent(3.0);
        nextCombo();
    }
    else if (gHops)
    {
        blink(llList2Integer(gLook, 0), TRUE);
        float wait = gEvery - (llGetTime() - gHopStart);
        if (gHopped == 0 || wait <= 0.0) crouch();
        else
        {
            gNext = WAITING;
            llSetTimerEvent(wait);
        }
    }
    else
    {
        blink(llList2Integer(gLook, 0), gIdle != "");
        if (gIdle == "a") rock();
        else if (gIdle == "b")
        {
            gNext = BREATHING;
            gBreath = 0;
            breathe();
        }
    }
}

settle()
{
    if (gTurns) gRot = <0.0, 0.0, 1.0, 0.0> * gRot; // half a turn
    pose(1.0, 1.0);
    gHopTime = llGetTime() - gHopStart;
    ++gHopped;
    if (gHops > 0) --gHops;
    carryOn();
}

// Stops everything and stands at gPos. The next timer event carries on.
stand()
{
    llSetKeyframedMotion([], []);
    if (gCombo >= 0)
    {
        gCombo = -1;
        show(gLook);
    }
    llSetRegionPos(gPos); // pose() alone can move only 10 m
    pose(1.0, 1.0);
    gNext = READY;
    llSetTimerEvent(0.2);
}

goHome()
{
    gPos = gHome;
    gRot = gHomeRot;
}

clearNumbers()
{
    gSince = llGetTime();
    gPoses = 0;
    gHopped = 0;
    gSkipped = 0;
    gHopTime = 0.0;
    gWorstMiss = 0.0;
}

startHops(integer count, integer turns, float every)
{
    gHops = count;
    gTurns = turns;
    gEvery = every;
    if (turns) goHome(); // so an even number of hops ends at home
    stand();
    clearNumbers();
}

report()
{
    float seconds = llGetTime() - gSince + 0.001; // never zero
    llOwnerSay("Report, " + (string)seconds + " s since the last idle or hop command"
        + "\nPose batches: " + (string)gPoses + ", per second: " + (string)(gPoses / seconds)
        + "\nHops: " + (string)gHopped + ", last hop: " + (string)gHopTime + " s"
        + "\nLargest landing error before correction: " + (string)(gWorstMiss * 100.0) + " cm, leaving out "
        + (string)gSkipped + " hops paused by editing"
        + "\nDistance from home now: " + (string)(llVecDist(llGetPos(), gHome) * 100.0) + " cm");
}

// Saves and shows a look chosen by hand, which also ends a cycle.
wear(list look)
{
    gLook = look;
    gCombo = -1;
    llLinksetDataWrite("g0.look", llDumpList2String(gLook, "|"));
    show(gLook);
    blink(llList2Integer(gLook, 0), gIdle != "" || gHops != 0);
}

// FALSE if the words are not a complete command.
integer obey(list words)
{
    string verb = llList2String(words, 0);
    string what = llList2String(words, 1);
    if (verb == "report") report();
    else if (verb == "idle" && (what == "a" || what == "b"))
    {
        gIdle = what;
        gHops = 0;
        stand();
        clearNumbers();
    }
    else if (verb == "rest")
    {
        gIdle = "";
        gHops = 0;
        stand();
    }
    else if (verb == "hop" && what == "") startHops(1, FALSE, 0.0);
    else if (verb == "hop" && what == "loop") startHops(-1, TRUE, 0.0);
    else if (verb == "hop" && (integer)what > 0) startHops((integer)what, TRUE, 0.0);
    else if (verb == "stress") startHops(-1, TRUE, 10.0);
    else if (verb == "cycle")
    {
        gHops = 0;
        stand();
        gCombo = 0;
    }
    else if (verb == "trait")
    {
        list digits = ["0", "1", "2"];
        integer eye = llListFindList(digits, [what]);
        integer crest = llListFindList(digits, [llList2String(words, 2)]);
        integer tail = llListFindList(digits, [llList2String(words, 3)]);
        if (eye < 0 || crest < 0 || tail < 0) return FALSE;
        wear([eye, crest, tail, llList2Integer(gLook, 3)]);
    }
    else if (verb == "accessory")
    {
        integer choice = llListFindList(["none", "cap", "hood", "crown"], [what]);
        if (choice < 0) return FALSE;
        if (choice) choice += 3; // faces 4, 5 and 6
        wear(llList2List(gLook, 0, 2) + choice);
    }
    else if (verb == "home")
    {
        if (gNext != STILL || gIdle != "") llOwnerSay("Send rest first, move me, then send home.");
        else
        {
            llLinksetDataDelete("g0.home");
            llResetScript();
        }
    }
    else return FALSE;
    return TRUE;
}

default
{
    state_entry()
    {
        llSetKeyframedMotion([], []); // looping motion survives a reset, a take and a copy
        gMe = llGetKey();
        llListen(CHANNEL, "", llGetOwner(), "");
        if (!partsFound()) return;

        // Linkset data outlives a reset, so the pet can still find its home and look
        list home = llParseString2List(llLinksetDataRead("g0.home"), ["|"], []);
        if (home == [])
        {
            // A pet taken mid-squash is shorter than at rest, so measure from its feet
            vector size = llGetScale();
            vector ahead = llRot2Fwd(llGetRot());
            home = [llGetPos() + <0.0, 0.0, 0.5 * (REST_SIZE.z - size.z)>, llAtan2(ahead.y, ahead.x)];
            llLinksetDataWrite("g0.home", llDumpList2String(home, "|"));
        }
        gHome = (vector)llList2String(home, 0);
        gHomeRot = llEuler2Rot(<0.0, 0.0, (float)llList2String(home, 1)>); // upright, same heading

        list look = llParseString2List(llLinksetDataRead("g0.look"), ["|"], []);
        integer i;
        for (i = 0; i < 4; ++i) gLook += (integer)llList2String(look, i);
        show(gLook);
        goHome();
        stand();
        clearNumbers();
        llOwnerSay("Gate 0 creature 1 is ready on channel " + (string)CHANNEL + ".");
    }

    on_rez(integer start)
    {
        llLinksetDataDelete("g0.home"); // the rez position becomes home
        llResetScript();
    }

    changed(integer change)
    {
        if (change & (CHANGED_LINK | CHANGED_OWNER | CHANGED_REGION_START)) llResetScript();
    }

    listen(integer channel, string name, key id, string message)
    {
        string text = llToLower(llStringTrim(message, STRING_TRIM));
        string me = llToLower(llGetObjectName()) + " ";
        integer mine = llSubStringIndex(text, me) == 0;
        if (mine) text = llDeleteSubString(text, 0, llStringLength(me) - 1);
        list words = llParseString2List(text, [" "], []);
        if (obey(words)) return;
        // An unknown first word may be another creature's name, so only answer what is clearly for me
        if (mine || ~llListFindList(["idle", "hop", "trait", "accessory"], [llList2String(words, 0)]))
            llOwnerSay("I don't understand: " + text);
    }

    timer()
    {
        if (llGetKey() != gMe) llSetTimerEvent(0.0); // left over from before a take. on_rez comes next
        else if (gNext == READY)
        {
            pose(1.0, 1.0); // again, in case the first came too soon after the motion stopped
            carryOn();
        }
        else if (gNext == WAITING) crouch();
        else if (gNext == CROUCHED) leap();
        else if (gNext == FLYING) land();
        else if (gNext == SQUASHED)
        {
            gNext = STRETCHED;
            pose(0.98, 1.04);
        }
        else if (gNext == STRETCHED) settle();
        else if (gNext == BREATHING) breathe();
        else if (gCombo >= 0 && gCombo < 27) nextCombo();
        else
        {
            gCombo = -1;
            show(gLook);
            carryOn();
        }
    }
}
