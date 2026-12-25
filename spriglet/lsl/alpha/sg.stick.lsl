// Spriglet pre-alpha, sg.stick: draws the cord from the tip of the worm stick to the worm in the grass. Nothing else.
// The object is named Spriglet worm stick. Optional link: sg_tip, where the cord begins. Its Z axis lies across the cord.

integer SG_CH = -7340217;
string T_CORD = TEXTURE_BLANK; // cord.png
integer LONGEST = 240; // seconds. A turn is over by then, even if nobody said so

integer gTip;

cord(key worm)
{
    if (worm == NULL_KEY)
    {
        llLinkParticleSystem(gTip, []);
        llSetTimerEvent(0.0);
        return;
    }
    llLinkParticleSystem(gTip, [PSYS_SRC_PATTERN, PSYS_SRC_PATTERN_DROP,
        PSYS_PART_FLAGS, PSYS_PART_RIBBON_MASK | PSYS_PART_TARGET_LINEAR_MASK, PSYS_SRC_TARGET_KEY, worm, PSYS_SRC_TEXTURE, T_CORD,
        PSYS_PART_START_COLOR, <0.95, 0.92, 0.85>, PSYS_PART_START_ALPHA, 1.0, PSYS_PART_START_SCALE, <0.03125, 0.03125, 0.0>,
        PSYS_PART_MAX_AGE, 1.0, PSYS_SRC_BURST_RATE, 0.1, PSYS_SRC_BURST_PART_COUNT, 1, PSYS_SRC_MAX_AGE, 0.0]);
    llSetTimerEvent((float)LONGEST);
}

default
{
    state_entry()
    {
        gTip = LINK_THIS;
        integer i;
        for (i = llGetNumberOfPrims(); i > 1; --i)
            if (llGetLinkName(i) == "sg_tip") gTip = i;
        cord(NULL_KEY); // particles survive a reset
        llListen(SG_CH, "", NULL_KEY, "");
    }

    on_rez(integer start) { llResetScript(); }

    listen(integer channel, string name, key id, string message)
    {
        if (llSubStringIndex(message, "SG1|CORD|") != 0 || llList2Key(llGetObjectDetails(id, [OBJECT_CREATOR]), 0) != llGetCreator()) return;
        string worm = llGetSubString(message, 9, -1);
        if (llStringLength(worm) == 36) cord((key)worm);
        else cord(NULL_KEY);
    }

    timer() { cord(NULL_KEY); }
}
