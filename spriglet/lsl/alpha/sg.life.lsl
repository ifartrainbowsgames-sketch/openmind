// Spriglet pre-alpha, sg.life: size and movement. Root link (the body), forward is +X.
// It also talks to the house: a grown-up has a place there, sits in it while he is shy, and sleeps without one.
// The only script that moves or resizes links. Colors are sg.look, words and menus are sg.menu.
// Owner commands: /7340 rest, and /7340 selftest, which lives here only because sg.net is short of memory

// ==== LAYOUT, from art/alpha/layout.json: adult boy, meters, seen from the middle of the body. ====
vector BODY = <0.38, 0.4038, 0.3419>;
float GROUND = 0.17095; // from the middle of the body down to the floor
list PARTS = ["sg_eyes", "sg_arm_l", "sg_arm_r", "sg_wear", "sg_tail", "sg_young", "sg_leaf"];
list PLACE = [<0.10757, 0.0, 0.07623>, <0.12002, 0.1191, -0.02998>, <0.12002, -0.1191, -0.02998>, <0.00052, 0.0, 0.20922>, <-0.15418, 0.0, -0.11695>,
    <-0.14215, -0.1421, -0.03487>, <0.0059, 0.013, -0.09895>];
list SIZE = [<0.33, 0.39, 0.39>, <0.37, 0.37, 0.37>, <0.37, 0.37, 0.37>, <0.338, 0.347, 0.176>, <0.37, 0.37, 0.37>,
    <0.97209, 0.81619, 0.99583>, <0.768, 0.828, 0.144>];
// sg_young is smaller at baby than in the bubble
vector BABY_SIZE = <0.81656, 0.6856, 0.8365>;
// While he talks, sg_leaf stands behind the words as a speech bubble. It is as large at every stage, because the words are
rotation TALK_TURN = <0.0, -0.70711, 0.0, 0.70711>;
vector TALK_PLACE = <-0.00588, 0.0, 0.41722>;
float TALK_HAT = 0.1;    // higher with a hat on
float TALK_RISE = 0.252; // the part of its height that does not grow with him
list SIZES = [0.46, 0.60, 0.78, 1.0]; // the whole frog at jelly, baby, kid, adult
float GIRL = 0.94;                     // adult girls
// A hidden mesh costs land impact by its size. What is not in use waits as a speck inside the body
vector SPECK = <0.01, 0.01, 0.01>;
// ==== END OF LAYOUT ====

integer SG_CH = -7340217;
integer CMD_CH = 7340;
integer TO_NET = 7340218;
integer TO_FROG = 7340219; // link messages for sg.life, sg.look and sg.menu

// Linkset data for his place, so that a reset does not lose it. sg.net clears it for a new owner
// sg.home   home.id of the house where he has a place. A grown-up without it sleeps
// sg.near   when he last heard his house, for a little one any house of his owner, then |its object key
// sg.in     in: he sits at his place. out: he came out, or somebody put him elsewhere. Empty after a rez
integer AWAY = 200; // seconds of silence before the house counts as gone. It speaks every minute

list STAGES = ["jelly", "baby", "kid", "adult"];

// Movements. Each pose: seconds to hold, width, height, left arm, right arm, tail and body turn in degrees
list BREATHE = [0.2, 1.005, 1.01, 0.0, 0.0, 0.0, 0.0,  0.2, 1.01, 1.02, 0.0, 0.0, 0.0, 0.0,  0.2, 1.012, 1.025, 0.0, 0.0, 0.0, 0.0,
    0.2, 1.006, 1.012, 0.0, 0.0, 0.0, 0.0];
list WAVE = [0.15, 1.0, 1.0, 0.0, 50.0, 0.0, 0.0,  0.2, 1.0, 1.01, 0.0, 120.0, 5.0, 0.0,  0.2, 1.0, 1.01, 0.0, 90.0, -5.0, 0.0,
    0.2, 1.0, 1.01, 0.0, 120.0, 5.0, 0.0,  0.2, 1.0, 1.01, 0.0, 90.0, -5.0, 0.0,  0.15, 1.0, 1.0, 0.0, 50.0, 0.0, 0.0];
list WIGGLE = [0.15, 1.0, 1.0, 0.0, 0.0, 14.0, 0.0,  0.15, 1.0, 1.0, 0.0, 0.0, -14.0, 0.0,  0.15, 1.0, 1.0, 0.0, 0.0, 10.0, 0.0,
    0.15, 1.0, 1.0, 0.0, 0.0, -10.0, 0.0];
list HAPPY = [0.12, 1.042, 0.93, 0.0, 0.0, 0.0, 0.0,  0.15, 0.982, 1.03, 60.0, 60.0, 10.0, 0.0,  0.12, 1.042, 0.93, 20.0, 20.0, -10.0, 0.0,
    0.15, 0.982, 1.03, 60.0, 60.0, 10.0, 0.0,  0.12, 1.048, 0.92, 0.0, 0.0, -10.0, 0.0,  0.12, 0.982, 1.03, 0.0, 0.0, 0.0, 0.0];
list EAT = [0.14, 1.024, 0.96, 25.0, 25.0, 0.0, 0.0,  0.24, 1.0, 1.0, 35.0, 35.0, 0.0, 0.0,  0.2, 1.024, 0.96, 25.0, 25.0, 0.0, 0.0,
    0.24, 1.0, 1.0, 35.0, 35.0, 0.0, 0.0,  0.2, 1.024, 0.96, 25.0, 25.0, 0.0, 0.0,  0.14, 1.018, 0.97, 0.0, 0.0, 0.0, 0.0,
    0.12, 0.991, 1.015, 0.0, 0.0, 0.0, 0.0];
list LOOK_ABOUT = [1.2, 1.0, 1.0, 0.0, 0.0, 0.0, 12.0,  0.9, 1.0, 1.0, 0.0, 0.0, 0.0, -10.0];
// Asleep in the bubble: jelly gives a little, first wide, then tall
list WOBBLE = [0.3, 1.012, 0.985, 0.0, 0.0, 0.0, 0.0,  0.3, 1.018, 0.975, 0.0, 0.0, 0.0, 0.0,  0.3, 1.008, 0.995, 0.0, 0.0, 0.0, 0.0,
    0.3, 0.992, 1.015, 0.0, 0.0, 0.0, 0.0,  0.3, 0.996, 1.01, 0.0, 0.0, 0.0, 0.0,  0.3, 1.004, 0.995, 0.0, 0.0, 0.0, 0.0];

// What the next timer event does
integer IDLE = 0;
integer PLAYING = 1;
integer CROUCHED = 2;
integer FLYING = 3;
integer RESTING = 4; // the builder is at work
integer gNext;
list gFrames;
integer gFrame;

list gLinks;   // link numbers in the order of PARTS, 0 if missing

vector gFoot; // the floor under him. Only a landing or a person moves it
vector gHome;
rotation gRot;
float gScale = 1.0;
integer gNear; // somebody is within 20 m
integer gSensed;

integer gStage = -1; // place in STAGES, -1 for a blank
integer gGirl;
integer gDressed;
integer gBubble; // sg.look shows the speech bubble, which is part of the leaf
integer gJumpyEnds; // the propeller cap makes him hop more until then
integer gTimid; // shy, curious or sick frogs do not hop about
integer gShy;    // below Friend
integer gAsleep; // grown up without a place

string gMe;       // animal_id and house, for a goodbye when the memory is already empty
key gHouse;
integer gPlaceAt; // when the house last said where his place is
vector gSeat;
rotation gSeatRot;
vector gDoor;     // his spot in front of the door
rotation gDoorRot;
integer gScanAt;  // when to stop collecting partners
list gFound;      // animal_id, name

vector times(vector a, vector b) { return <a.x * b.x, a.y * b.y, a.z * b.z>; }

integer selected()
{
    return llList2Integer(llGetObjectDetails(llGetKey(), [OBJECT_SELECT_COUNT]), 0) > 0;
}

// ---- Layout

findParts()
{
    gLinks = [];
    integer p;
    for (p = 0; p < 7; ++p)
    {
        integer found;
        integer i;
        for (i = llGetNumberOfPrims(); i > 1; --i)
            if (llGetLinkName(i) == llList2String(PARTS, p)) found = i;
        gLinks += found;
    }
}

// Only the body touches the ground, and hops need its shape
setPhysics()
{
    list params = [PRIM_PHYSICS_SHAPE_TYPE, PRIM_PHYSICS_SHAPE_CONVEX];
    integer p;
    for (p = 0; p < 7; ++p)
        if (llList2Integer(gLinks, p)) params += [PRIM_LINK_TARGET, llList2Integer(gLinks, p), PRIM_PHYSICS_SHAPE_TYPE, PRIM_PHYSICS_SHAPE_NONE];
    llSetLinkPrimitiveParamsFast(LINK_THIS, params);
}

// What this stage shows, in the order of PARTS
integer inUse(integer p)
{
    if (p == 0) return TRUE;
    if (p < 3) return gStage >= 1;
    if (p == 3) return gStage >= 1 && gDressed;
    if (p == 4) return gStage >= 2;
    return gStage < 2;
}

// One batched call for all links. The soles stay on the floor whatever the size.
pose(float wide, float tall, float left, float right, float tail, float turn)
{
    vector grow = <wide, wide, tall> * gScale;
    list params = [PRIM_POSITION, gFoot + <0.0, 0.0, GROUND * grow.z>,
        PRIM_ROTATION, llEuler2Rot(<0.0, 0.0, turn * DEG_TO_RAD>) * gRot, PRIM_SIZE, times(BODY, grow)];
    integer p;
    for (p = 0; p < 7; ++p)
    {
        integer link = llList2Integer(gLinks, p);
        if (link)
        {
            vector size = times(llList2Vector(SIZE, p), grow);
            vector place = times(llList2Vector(PLACE, p), grow);
            if (p == 5 && gStage == 1) size = times(BABY_SIZE, grow);
            else if (!inUse(p))
            {
                size = SPECK;
                place = ZERO_VECTOR;
            }
            rotation turned;
            vector angle;
            // Forward is +X, so his left arm is at +Y and rises with a positive turn about X
            if (p == 1) angle.x = left;
            else if (p == 2) angle.x = -right;
            else if (p == 4) angle.z = tail;
            turned = llEuler2Rot(angle * DEG_TO_RAD);
            if (p == 6 && gBubble)
            {
                size = llList2Vector(SIZE, 6);
                place = TALK_PLACE + <0.0, 0.0, TALK_HAT * inUse(3)>;
                place = <place.x * gScale, 0.0, (place.z - TALK_RISE) * gScale + TALK_RISE>;
                turned = TALK_TURN;
            }
            params += [PRIM_LINK_TARGET, link, PRIM_POS_LOCAL, place, PRIM_SIZE, size,
                PRIM_ROT_LOCAL, turned];
        }
    }
    llSetLinkPrimitiveParamsFast(LINK_THIS, params);
}

stand() { pose(1.0, 1.0, 0.0, 0.0, 0.0, 0.0); }

// Takes the place where he is now as the place where he stands.
adopt()
{
    vector size = llGetScale();
    vector ahead = llRot2Fwd(llGetRot());
    gFoot = llGetPos() - <0.0, 0.0, GROUND * size.z / BODY.z>;
    gRot = llEuler2Rot(<0.0, 0.0, llAtan2(ahead.y, ahead.x)>);
    gHome = gFoot;
}

// A person may have moved or turned him while he stood still.
noticeMove()
{
    if (gNext != IDLE) return;
    if (llVecDist(llGetPos(), gFoot + <0.0, 0.0, GROUND * gScale>) > 0.05
        || llVecDist(llRot2Fwd(llGetRot()), llRot2Fwd(gRot)) > 0.1)
    {
        adopt();
        if (llLinksetDataRead("sg.in") == "in") llLinksetDataWrite("sg.in", "out");
    }
}

// ---- Movement

play(list frames)
{
    if (gNext == RESTING || gNext == FLYING || gNext == CROUCHED || selected()) return;
    noticeMove();
    gFrames = frames;
    gFrame = 0;
    gNext = PLAYING;
    llSetTimerEvent(0.05);
}

// Height of the floor under a point, or -1000 if there is none within reach
float floorAt(vector at)
{
    list hits = llCastRay(at + <0.0, 0.0, 0.3>, at - <0.0, 0.0, 0.3>,
        [RC_REJECT_TYPES, RC_REJECT_AGENTS, RC_DATA_FLAGS, RC_GET_ROOT_KEY, RC_MAX_HITS, 4]);
    integer count = llList2Integer(hits, -1);
    integer i;
    for (i = 0; i < count; ++i)
    {
        if (llList2Key(hits, i * 2) != llGetKey())
        {
            vector spot = llList2Vector(hits, i * 2 + 1);
            return spot.z;
        }
    }
    return -1000.0;
}

integer wayIsClear(vector to)
{
    float here = floorAt(gFoot);
    if (here < -999.0) return FALSE; // nothing below, or the ray was refused
    float drop = floorAt(to) - here;
    if (drop > 0.03 || drop < -0.03) return FALSE;
    vector up = <0.0, 0.0, GROUND * gScale>;
    list hits = llCastRay(gFoot + up, to + (to - gFoot) + up,
        [RC_REJECT_TYPES, RC_REJECT_AGENTS, RC_DATA_FLAGS, RC_GET_ROOT_KEY, RC_MAX_HITS, 4]);
    integer count = llList2Integer(hits, -1);
    integer i;
    for (i = 0; i < count; ++i)
        if (llList2Key(hits, i * 2) != llGetKey()) return FALSE;
    return TRUE;
}

// Turns, checks the floor and crouches. FALSE if he should stay.
integer startHop()
{
    if (gStage < 2 || gTimid || llGetAttached()) return FALSE;
    rotation turn = gRot * llEuler2Rot(<0.0, 0.0, llFrand(2.0) - 1.0>);
    vector back = gHome - gFoot;
    if (llVecMag(back) > 0.75) turn = llEuler2Rot(<0.0, 0.0, llAtan2(back.y, back.x)>);
    if (!wayIsClear(gFoot + <0.25 * gScale, 0.0, 0.0> * turn)) return FALSE;
    gRot = turn;
    pose(1.06, 0.90, 0.0, 0.0, 0.0, 0.0);
    gNext = CROUCHED;
    llSetTimerEvent(0.15);
    return TRUE;
}

// The Gate 0 hop. No link may be moved by script while it runs
leap()
{
    float time = 7.0 / 45.0;
    float s = gScale;
    rotation up = llEuler2Rot(<0.0, -8.0 * DEG_TO_RAD, 0.0>);
    rotation down = llEuler2Rot(<0.0, 8.0 * DEG_TO_RAD, 0.0>);
    stand();
    llSetKeyframedMotion([
        <0.0625, 0.0, 0.075> * s * gRot, up, time,
        <0.0625, 0.0, 0.025> * s * gRot, down, time,
        <0.0625, 0.0, -0.025> * s * gRot, down, time,
        <0.0625, 0.0, -0.075> * s * gRot, up, time], []);
    gNext = FLYING;
    llSetTimerEvent(29.0 / 45.0);
}

land()
{
    llSetKeyframedMotion([], []);
    gFoot += <0.25 * gScale, 0.0, 0.0> * gRot;
    gNext = PLAYING;
    gFrames = [0.1, 1.08, 0.86, 0.0, 0.0, 0.0, 0.0,  0.1, 0.98, 1.04, 0.0, 0.0, 0.0, 0.0];
    gFrame = 0;
    llSetTimerEvent(0.05);
}

nextFrame()
{
    if (selected()) // somebody is moving him. Let go
    {
        gNext = IDLE;
        llSetTimerEvent(5.0);
        return;
    }
    if (gFrame < llGetListLength(gFrames))
    {
        list f = llList2List(gFrames, gFrame, gFrame + 6);
        gFrame += 7;
        pose(llList2Float(f, 1), llList2Float(f, 2), llList2Float(f, 3), llList2Float(f, 4), llList2Float(f, 5), llList2Float(f, 6));
        llSetTimerEvent(llList2Float(f, 0));
    }
    else
    {
        stand();
        gFrames = [];
        gNext = IDLE;
        llSetTimerEvent(2.0 + llFrand(3.0));
    }
}

// The last hops, straight ahead. sg.net removes the object soon after
goAway()
{
    llSetTimerEvent(0.0);
    stand();
    float time = 7.0 / 45.0;
    list frames;
    integer i;
    for (i = 0; i < 5; ++i)
        frames += [<0.0625, 0.0, 0.075> * gScale * gRot, ZERO_ROTATION, time, <0.0625, 0.0, 0.025> * gScale * gRot, ZERO_ROTATION, time,
            <0.0625, 0.0, -0.025> * gScale * gRot, ZERO_ROTATION, time, <0.0625, 0.0, -0.075> * gScale * gRot, ZERO_ROTATION, time];
    if (!llGetAttached()) llSetKeyframedMotion(frames, []);
    gNext = RESTING;
}

integer nearby() { return llGetUnixTime() - (integer)llList2String(llParseString2List(llLinksetDataRead("sg.near"), ["|"], []), 0) < AWAY; }

// A shy frog goes to his place, a friend comes out, and so does one who lost his place. After that only his owner moves him.
// TRUE if he moved. The house is within 20 meters, so he never crosses a region.
integer settle()
{
    if (gNext != IDLE || gStage != 3 || llGetUnixTime() - gPlaceAt > AWAY || llGetAttached() || selected()) return FALSE;
    noticeMove();
    string where = llLinksetDataRead("sg.in");
    vector to = gSeat;
    rotation turn = gSeatRot;
    string next = "in";
    if (where == "in" && (gAsleep || !gShy))
    {
        to = gDoor;
        turn = gDoorRot;
        next = "out";
    }
    else if (where == "out" || gAsleep || !gShy) return FALSE;
    else if (where == "in" && llVecDist(gFoot, gSeat) < 0.05) return FALSE; // further only if the house was moved
    if (llVecDist(llGetPos(), to) > 25.0) return FALSE;
    if (!llSetRegionPos(to + <0.0, 0.0, GROUND * gScale>)) return FALSE;
    gFoot = gHome = to;
    vector ahead = llRot2Fwd(turn);
    gRot = llEuler2Rot(<0.0, 0.0, llAtan2(ahead.y, ahead.x)>);
    llLinksetDataWrite("sg.in", next);
    stand();
    if (!gAsleep) play(HAPPY);
    return TRUE;
}

// He stands still. Choose what comes next.
idle()
{
    integer now = llGetUnixTime();
    if (now - gSensed >= 15)
    {
        gSensed = now;
        llSensor("", NULL_KEY, AGENT_BY_LEGACY_NAME, 20.0, PI);
    }
    if (settle())
    {
        if (gNext == IDLE) llSetTimerEvent(5.0);
        return;
    }
    if (!gNear || gStage < 0 || llGetAttached())
    {
        llSetTimerEvent(20.0);
        return;
    }
    if (selected())
    {
        llSetTimerEvent(5.0);
        return;
    }
    noticeMove();

    float dice = llFrand(1.0);
    if (gStage > 1 && now < gJumpyEnds) dice *= 0.5; // hop or wiggle, never just breathe
    if (gStage == 0) play(WOBBLE);
    else if (gAsleep) play(BREATHE);
    else if (dice < 0.2 && startHop()) return;
    else if (dice < 0.4 && gStage >= 2) play(WIGGLE);
    else if (dice < 0.5) play(LOOK_ABOUT);
    else play(BREATHE);
}

// Reads stage and sex, and takes that size. In the air the pose waits for the landing.
refresh()
{
    gStage = -1;
    gAsleep = FALSE;
    if (llLinksetDataRead("sg.id") != "" || llLinksetDataRead("sg.demo") != "")
    {
        list now = llParseStringKeepNulls(llLinksetDataRead("sg.state"), ["|"], []);
        gStage = llListFindList(STAGES, [llList2String(now, 2)]);
        if (gStage < 0) gStage = 0; // a stage this script does not know, or none yet
        gGirl = llList2String(now, 1) == "f";
        gDressed = llList2String(now, 12) != "";
        gJumpyEnds = 0;
        if (llList2String(now, 12) == "propeller_cap") gJumpyEnds = (integer)llList2String(now, 13);
        gShy = (integer)llList2String(now, 5) < 2;
        gTimid = gShy || llList2String(now, 7) == "1";
        gAsleep = gStage == 3 && llLinksetDataRead("sg.id") != "" && llLinksetDataRead("sg.home") == "";
    }
    if (gNext == RESTING) return;
    noticeMove();
    gScale = llList2Float(SIZES, 0);
    if (gStage >= 0) gScale = llList2Float(SIZES, gStage);
    if (gStage == 3 && gGirl) gScale *= GIRL;
    if (gNext == IDLE || gNext == PLAYING) stand();
}

// Something about his place changed. sg.look closes or opens his eyes, sg.menu asks for a home
moved()
{
    refresh();
    llMessageLinked(LINK_THIS, TO_FROG, "HOME", NULL_KEY);
    settle();
}

// For gifts and partners nearby
string mood()
{
    if (gStage == 0 || gAsleep) return "asleep";
    if (gShy) return "shy";
    if (!nearby()) return "away"; // from his home
    return "ready";
}

// Another frog, or a gift that looks for one
hearFrog(key who, string name, list words)
{
    list now = llParseStringKeepNulls(llLinksetDataRead("sg.state"), ["|"], []);
    if (llList2String(words, 1) == "PARTNER?")
    {
        llRegionSayTo(who, SG_CH, "SG1|PARTNER|" + llLinksetDataRead("sg.id") + "|" + llList2String(now, 1) + "|" + llList2String(now, 2) + "|" + mood());
        // A partner must have checked in within the last 120 seconds
        if (gStage == 3 && !gAsleep) llMessageLinked(LINK_THIS, TO_NET, "FRESH", NULL_KEY);
    }
    else if (gScanAt && llList2String(words, 4) == "adult" && llList2String(words, 5) == "ready" && llList2String(words, 3) != llList2String(now, 1)
        && llListFindList(gFound, [llList2String(words, 2)]) < 0 && llGetListLength(gFound) < 18) gFound += [llList2String(words, 2), name];
}

hearHouse(key house, list words)
{
    string verb = llList2String(words, 1);
    string from = llList2String(words, 2);
    string home = llLinksetDataRead("sg.home");
    if (verb == "HOME?")
    {
        if (gStage < 3 || home == from) llLinksetDataWrite("sg.near", (string)llGetUnixTime() + "|" + (string)house);
        // If his own house is here he names it, and this one keeps no place for him. Otherwise he asks for one
        else if (!nearby()) home = "";
        llRegionSayTo(house, SG_CH, "SG1|FROG|" + llLinksetDataRead("sg.id") + "|" + home + "|" + llLinksetDataRead("sg.state"));
    }
    else if (verb == "EMPTY") llMessageLinked(LINK_THIS, TO_FROG, "EMPTY", NULL_KEY);
    else if (gStage != 3) return;
    else if (verb == "PLACE" && llGetListLength(words) == 7)
    {
        if (home != "" && home != from && nearby()) return; // one place is enough
        gMe = llLinksetDataRead("sg.id");
        gHouse = house;
        gPlaceAt = llGetUnixTime();
        gSeat = (vector)llList2String(words, 3);
        gSeatRot = (rotation)llList2String(words, 4);
        gDoor = (vector)llList2String(words, 5);
        gDoorRot = (rotation)llList2String(words, 6);
        llLinksetDataWrite("sg.near", (string)gPlaceAt + "|" + (string)house);
        if (home == from) settle();
        else
        {
            llLinksetDataWrite("sg.home", from);
            llLinksetDataDelete("sg.in");
            moved();
            llMessageLinked(LINK_THIS, TO_NET, "CHECK", NULL_KEY); // he was asleep and did not check in
        }
    }
    else if (verb == "FULL" && home == from) // his owner made room
    {
        llLinksetDataDelete("sg.home");
        moved();
    }
}

// Both entries of contracts/signature-vectors.v1.json. The key is the published test key, not a secret.
selfTest()
{
    string secret = "00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff";
    list regions = ["Test Region", "Café Zoë ☕"];
    list wanted = ["ANEm1aUDYc062s7r3MdC6VRFjFh6hzicslXWQZHKmKM=", "LI540AgHd3ThQWtt9TbAHB37YkPgrhgeqUcsHPcorLg="];
    integer passed;
    integer i;
    for (i = 0; i < 2; ++i)
    {
        string body = "{\"animal_id\":\"99999999-8888-4777-8666-555555555555\",\"epoch\":3,\"region\":\""
            + llList2String(regions, i) + "\",\"sent_at\":1798761600}";
        string got = llHMAC(secret, "SPRIGLET1\n/v1/check-in\n11111111-2222-4333-8444-555555555555\naaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee\n" + body, "sha256");
        if (got == llList2String(wanted, i)) ++passed;
        else llOwnerSay("Vector " + (string)(i + 1) + " gave " + got + ", not " + llList2String(wanted, i));
    }
    if (passed == 2) llOwnerSay("Signature self-test: PASS");
    else llOwnerSay("Signature self-test: FAIL. Do not use this frog with a server.");
}

default
{
    state_entry()
    {
        llSetKeyframedMotion([], []); // it survives a reset and a take
        findParts();
        setPhysics();
        integer p;
        for (p = 0; p < 7; ++p)
            if (!llList2Integer(gLinks, p) && llGetOwner() == llGetCreator()) llOwnerSay("Missing link: " + llList2String(PARTS, p) + ". I go on without it.");
        adopt();
        refresh();
        llListen(CMD_CH, "", llGetOwner(), "");
        llListen(SG_CH, "", NULL_KEY, "");
        if (llLinksetDataRead("sg.id") != "") llSay(SG_CH, "SG1|PLACE?");
        llSetTimerEvent(2.0);
    }

    on_rez(integer start)
    {
        // He is somewhere else now. His own house gets 10 seconds to answer before he asks another one
        llLinksetDataDelete("sg.in");
        if (llLinksetDataRead("sg.home") != "") llLinksetDataWrite("sg.near", (string)(llGetUnixTime() - AWAY + 10));
        llResetScript();
    }

    changed(integer change)
    {
        if ((change & CHANGED_LINK) && gNext != RESTING) llResetScript();
        if ((change & CHANGED_REGION_START) && llLinksetDataRead("sg.home") != "") // the house needs a moment as well
            llLinksetDataWrite("sg.near", (string)llGetUnixTime() + "|" + llList2String(llParseString2List(llLinksetDataRead("sg.near"), ["|"], []), 1));
        if (change & (CHANGED_OWNER | CHANGED_REGION_START)) llResetScript();
    }

    listen(integer channel, string name, key id, string message)
    {
        if (channel == SG_CH)
        {
            if (gStage < 0 || llLinksetDataRead("sg.id") == "" || llLinksetDataRead("sg.state") == "" || llSubStringIndex(message, "SG1|") != 0) return;
            list details = llGetObjectDetails(id, [OBJECT_OWNER, OBJECT_CREATOR]);
            if (llList2Key(details, 0) != llGetOwner() || llList2Key(details, 1) != llGetCreator()) return;
            list words = llParseStringKeepNulls(message, ["|"], []);
            if (llSubStringIndex(message, "SG1|PARTNER") == 0) hearFrog(id, name, words);
            else hearHouse(id, words);
            return;
        }
        string command = llToLower(llStringTrim(message, STRING_TRIM));
        if (command == "selftest") selfTest();
        else if (command == "rest" && gNext == RESTING) llResetScript();
        else if (command == "rest") // full size and still, so the builder can look
        {
            llSetKeyframedMotion([], []);
            gNext = RESTING;
            llSetTimerEvent(0.0);
            gScale = 1.0;
            stand();
            llOwnerSay("Resting at full size. Say it again to go on.");
        }
    }

    link_message(integer sender, integer number, string text, key id)
    {
        if (number != TO_FROG) return;
        list words = llParseStringKeepNulls(text, ["|"], []);
        string verb = llList2String(words, 0);
        if (verb == "STATE")
        {
            integer before = gStage;
            refresh();
            if (before == 0 && gStage == 1) play(HAPPY); // the bubble popped
            if (before != gStage && llLinksetDataRead("sg.id") != "") llSay(SG_CH, "SG1|PLACE?"); // grown up, or just woken
        }
        else if (verb == "GIFT")
        {
            refresh();
            if (llList2String(words, 2) == "wear") play(HAPPY);
            else play(EAT);
        }
        else if (verb == "WORE")
        {
            refresh();
            play(HAPPY);
        }
        else if (verb == "BUBBLE")
        {
            gBubble = (integer)llList2String(words, 1);
            if (gNext == IDLE) stand(); // otherwise the next pose does it
        }
        else if (verb == "SCAN")
        {
            gFound = [];
            gScanAt = llGetUnixTime() + 2;
            llSay(SG_CH, "SG1|PARTNER?");
            llMessageLinked(LINK_THIS, TO_NET, "FRESH", NULL_KEY);
            if (gNext == IDLE) llSetTimerEvent(3.0);
        }
        else if (verb == "FREED")
        {
            if (gMe != "") llRegionSayTo(gHouse, SG_CH, "SG1|GONE|" + gMe);
            goAway();
        }
        else if (verb == "BRED") play(HAPPY);
        else if (verb == "PLAY" && gStage >= 0 && !gAsleep)
        {
            string what = llList2String(words, 1);
            if (gStage == 0) play(WOBBLE);
            else if (what == "wave") play(WAVE);
            else if (what == "happy") play(HAPPY);
            else play(WIGGLE);
        }
        else if (verb == "DEAD")
        {
            gStage = -1; // no more movement
            llSetKeyframedMotion([], []);
            gNext = IDLE;
        }
    }

    sensor(integer count) { gNear = TRUE; }

    no_sensor() { gNear = FALSE; }

    timer()
    {
        if (gScanAt && llGetUnixTime() >= gScanAt)
        {
            gScanAt = 0;
            llMessageLinked(LINK_THIS, TO_FROG, "PARTNERS|" + llDumpList2String(gFound, "|"), NULL_KEY);
            gFound = [];
        }
        if (gNext == PLAYING) nextFrame();
        else if (gNext == CROUCHED) leap();
        else if (gNext == FLYING) land();
        else if (gNext == IDLE) idle();
    }
}
