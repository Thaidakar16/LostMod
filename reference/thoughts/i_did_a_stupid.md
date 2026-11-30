# The Stupid:
In short, my current vertical scroll system assumes I cannot rely on screen wrapping, so it uses a complicated method to get around it. HOWEVER, that assumption was correct when based on a certain decision I made a while ago. However, since then, I have changed that decision. Because of that change, I can use screen wrapping. 
(If this description feels vague, that is because it is. I would bore you to death in I explained it in full. My best friend can testify to that.)

# The Fix:
Because I can use screen wrapping, all of my snap-back logic is pointless. In fact, it only serves to increase the complexity and resource usage. It is going to go. I'm going to remove most of my current logic and replace it with a much simpler system, one that will be very similar to the original vertical updates. (Or, if I'm feeling like optimizing, it will look more like the original horizontal system).

# The Technical:
Okay, I said I wasn't going to explain it, but I will, for ... reasons. (Those reasons *definitely* not being because I'm procrastinating erasing a month of work)

## The Base System:
In order to get my split screen mod to work, I need to update things halfway through the frame. (Technically there is a way to do without, but it has no benefits)
The SNES does not let you write to the display at the same time as it is reading, because doing so causes glitches. So, most visual updates happen between frames in a time called Vblank (**V**ertical **blank**). As said, this always happens **between** frames, but we need to update the screen mid-frame. 

There is 2 ways to update **visual** elements mid-frame. Both happen when the screen is not drawing. The options are HDMA or IRQ + Fblank.

### HDMA Explained:
HDMA stands for **H**blank **DMA**. (Not much better). Those stand for **H**orizontal **blank** and **D**irect **M**edia **T**ransfer. An HDMA can be set up to occur at any chosen scanline.

#### DMA:
DMA is just a way to transfer data that bypasses the CPU. 

The cpu would have to read the code that means load, read where it needs to load from, then read that value, store it to the Accumulator (main value for working with), then read the code that means store, then read where it needs to store, and finally overwrite the old value. This would be needed PER VALUE. (Yes you nerds, I am aware of MVP and MVN, but I don't care to explain them.)

DMA solves this problem by being much faster. After it has been set up, DMA loads directly from A and stores directly to B and auto-increments to the next A and B.

#### Hblank:
The SNES is built around how CRT TVs work. To simplify, CRT TVs print line by line, left to right. In between lines, there is a short interval where the "cursor" moves back to the left. It doesn't print during this period, so assuming your timing is correct and the write is fast enough, you can safely write to the screen in this small interval, hence the use of a DMA.

### IRQ + Fblank Explained:
#### IRQ:
An IRQ is an **I**nterupt **R**e**Q**uest. It asks the CPU to finish up whatever instruction it is currently working on, then jump to the IRQ code block. The IRQ can be set up to trigger at a certain scanline, a certain PPU dot (pixel in the line), or even both the scanline and the PPU dot. 

#### Fblank:
After we have interrupted the main code using an IRQ, we can then do whatever we want within the normal bounds. So, still no screen writing while reading. So, we perform a **F**orced **blank**. The Fblank essentially turns the screen off, letting us write to the screen without problem.

### The Tradeoffs:
HDMA has the distinct benefit of having no negative effect on the screen. i.e. any visual change made was entirely our choice. It has the distinct downside of being limited to a small amount of data transfer (about 1-4 bytes), limiting what you can do with it. Its main uses are: color effects, windowing effects, Mode 7 perspective & bending, mosaics, and scroll values. These can all be used in clever ways to make a whole range of effects, but for this mod, the important one is the ability to change the scroll values.

IRQ + Fblank has the advantage have having no limit on what you can change. But, it has the large downside of forcing the screen off. The CRT doesn't just stop though. It instead prints nothing during that period. In other words, it forces a black line onto the screen. The more time spent transferring, the bigger the line. 

### The Original Choice:
When I first came to this mod, I realized that if I put both players' tilemap data on the same background, I could change between them with just scroll changes. I then came up with a system to fix the absence of screen wrapping. That is the system I have been developing for the past month. I thought this was the better decision because it meant I could control exactly how the split between screens looked (I even contemplated making it grey to match the HUD).

#### The Flaw:
Later down the road, I realized a problem; while this system would work for the 2 backgrounds (the level and the parallax background), it could do nothing for the sprites. If there was an enemy at the bottom of Player 1's screen, or the top of Player 2's screen, it would render fully, which would look very incorrect. I briefly thought about using window effects to fix this (wouldn't work very well) or even editing the sprite data directly. However, I was already planning on having a divider between screens. So, it didn't take long for me to change my prior decision.

### The New Choice:
Using IRQ + Fblank fixes the sprite problem because it allows me to change the sprite position mid-frame, allowing me to visually cut the sprites in half by moving them to a different location mid-frame.
However, I didn't think of the ramifications thid change would have on the screen update system. When I made this decision change, I had already mentally "set in stone" that the "same background method" was the best method. I didn't even think to consider that using Fblank unlocks the option of changing the **whole tilemap** base address.

#### The Significance: 
Because I can change the tilemap base address, I no longer need to put both players on the same tilemap. Instead, I can use 2 smaller tilemaps, one for each player. This allows me to use screen wrapping, which removes the need for the snap-back system.

##### The numbers:
The old system uses 1-3 metatile rows per background and 1 metatile column per background. In the worst case scenario, That is 12 rows and 4 columns, 256 metatiles, or 1024 tiles. 

The new system will instead use 1 row and column per background. Depending on how I choose to to it, the new system could either have a maximum of 100 metatiles (400 tiles), or more likely, 108 metatiles (432 tiles). (The second, bigger number comes at the benefit of simpler logic) 

For reference, the original uses a maximum of 2 rows (these are 20 metatiles long) and 2 columns, which is 72 metatiles (288 tiles). The old logic takes up **over 3.5 times** as much resources, whereas the new system will only take up **1.4-1.5** times as much, which is less than the **2 times** as many screens. 

