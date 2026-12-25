// Spriglet setup helper, sg.artkit. Never ships. Put it into a plain prim, drag the uploaded frog textures in, touch it.
// It says the ART CONFIG lines for sg.look to its owner, and which files are missing or not full permission.

// The file names in art/alpha/textures, in the order of sg.look. tools/check_lsl.py compares them
list FROG = ["skin", "belly", "feet", "tails", "eyelids", "eyes_a", "eyes_b", "pattern_spots", "pattern_clear", "pattern_freckles",
    "pattern_bands", "pattern_hearts", "pattern_stars", "pattern_strawberry", "pattern_galaxy", "glitter", "glitter_rainbow",
    "young_tail", "young_sparkle", "young_sparkle_rainbow", "jelly", "wear", "speech"];
list STICK = ["cord"]; // for sg.stick

integer FULL = 57344;  // PERM_COPY | PERM_MODIFY | PERM_TRANSFER. Without all three a script cannot read the ID
integer LONGEST = 900; // llOwnerSay cuts off at 1024 bytes

list gHave; // file name in small letters without .png, name in the prim

look()
{
    gHave = [];
    integer i;
    for (i = llGetInventoryNumber(INVENTORY_TEXTURE) - 1; i >= 0; --i)
    {
        string item = llGetInventoryName(INVENTORY_TEXTURE, i);
        string name = llToLower(llStringTrim(item, STRING_TRIM));
        if (llGetSubString(name, -4, -1) == ".png") name = llGetSubString(name, 0, -5);
        gHave += [name, item];
    }
}

// Says the lines in blocks. Gives back what is wrong with the files
string lines(list files)
{
    string wrong;
    string block;
    integer i;
    for (i = 0; i < llGetListLength(files); ++i)
    {
        string file = llList2String(files, i);
        string value = "TEXTURE_BLANK";
        integer at = llListFindList(gHave, [file]);
        if (at < 0) wrong += "\nMissing: " + file + ".png";
        else
        {
            string item = llList2String(gHave, at + 1);
            if ((llGetInventoryPermMask(item, MASK_OWNER) & FULL) != FULL) wrong += "\nNot full permission: " + item;
            else value = "\"" + (string)llGetInventoryKey(item) + "\"";
        }
        block += "\nstring T_" + llToUpper(file) + " = " + value + ";";
        if (llStringLength(block) > LONGEST - 90)
        {
            llOwnerSay(block);
            block = "";
        }
    }
    if (block != "") llOwnerSay(block);
    return wrong;
}

default
{
    state_entry() { llOwnerSay("Drag the textures into me, then touch me."); }

    touch_start(integer count)
    {
        if (llDetectedKey(0) != llGetOwner()) return;
        look();
        llOwnerSay("For the ART CONFIG block of sg.look, without the VOICES and POP lines:");
        string wrong = lines(FROG);
        if (wrong == "") llOwnerSay("All " + (string)llGetListLength(FROG) + " frog textures are there.");
        else llOwnerSay("Not ready:" + wrong);
        if (llListFindList(gHave, STICK) < 0) return;
        llOwnerSay("For sg.stick:");
        wrong = lines(STICK);
        if (wrong != "") llOwnerSay("Not ready:" + wrong);
    }
}
