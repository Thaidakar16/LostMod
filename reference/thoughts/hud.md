The HUD has proven to be problematic.

# Options
I have come up with 3 approaches.

## 1. Full HUD
This would consist of 6 sprites and 2 window spacers on the left to make up the hud. It looks the best out of all of my options. It shows all the information that the original HUD did. The problem is that 6 32x32 sprites is very costly. I planned on using some tricky tile base address swapping during the irq+fblank to half the cost, but it turns out that the tilemap base can only be changed in strides of $2000 for the base and $1000 for the gap. There is not enough reclaimable vram for that to work well.

## 2. No HUD
Very simple. It doesn't put any extra strain on any system, which is a plus. I would move the area and window that hides the update to be on either side, centering the screens. Opening the select menu would make the original HUD load.

## 3. The most complex think I can think of (mini-HUDs)
Very not simple. Simply put, this option consists of 2 small HUDs, one for each player. These are 4 tiles wide and 3 tiles tall. In terms of looks, this is the compromise. It is able to show one item and the health bar for each player, as well as a "mini-profile". This compromise would have the benefit of miraculously taking up just 1 32x32 tile staging space (and doesn't use the switching method from #1). The cost comes at the price of higher complexity and somewhat worse looks. Because of how high the complexity is, I would prefer to try to execute the first proposal, but because the tile base swapping would most likely not work out, it would take 6 32x32 spots. I cannot live with that as it limits the game to a max of 3 enemies at a time.

# Execution
I will try to do number 3. It will come at the cost of more calculation, creating more lag. My plan for this is to come back and see if I can optimize after the mod works. Additionally, I will try to make sure that emulator overclocking works properly, which could fix the lag.

## How it works
As mentioned, this HUD approach is **EXTREMELY** complex. It sounds like magic on paper because it makes 2 4x3 (tile) HUDs by using only one 4x4 (tile) space. This is **not** accomplished with a reupload; those take forever and would make my Fblank line bigger.

The trick is that it doesn't just use that 4x4 space; it also uses 2 more locations. The first is the original cursor square. The second is the static sprite sheet. 

Honestly, it is easier to show rather than tell. This is what a mini HUD will look like: 
<p align="center">
    <img src="../images/miniHud.png" alt="Mini Hud" width="320" style="image-rendering: pixelated;">
</p>

How will I get there?

We will have this in Vram:
<p align="center">
    <img src="../images/VramSlot.png" alt="Mini Hud" width="320" style="image-rendering: pixelated;">
</p>

The upside down health bar will be windowed out. Then, I will place grey sprites (sourced from the original location of the cursor) on top of the upside down profile. Finally, I'll load the inventory object as sprites from the static sheet.

Then I'll do the same for player 2, but I'll first mirror the sprite vertically and horizontally.
