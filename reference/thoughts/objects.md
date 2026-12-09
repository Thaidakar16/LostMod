 # Objects:
(these notes could be entirely wrong if my understanding is wrong)
The game has objects. These objects are custom, not just sprites. A level loads a table of X and Y cords, The width and the height (technically half width/height), the "place type", the "place flags", and the "place pool".

The place type is really just an index of where the rest of the data/scripting is for this object.

All of these are SOLELY for the purpose of spawning. These values are not updated unless an object is de-loaded or destroyed. It can also be described as the pool of all objects that can be loaded via scrolling in the level. There is a different table for active objects. (There is also another table, at  placeType * 0x15 + 0x8000. This table has even more loading details). 
## Active Objects:
The game uses the data from the objTable (described above) to construct the active objects table. in my codebase, all of the data in this table starts with "obj", for example, the current world X position of an object is objX,X where X is the object index.
The table can hold 20 active objects. So, all of the per object fields are spaced 0x28 bytes apart (40 in decimal, 2 bytes per object)
<details>
<summary>There is <b>A LOT</b> of per object fields. As in 49 different fields: </summary>
objBoxTop<br>
objBoxBottom<br>
objBoxLeft<br>
objBoxRight<br>
objFlags<br>
objArgHp<br>
objDamage<br>
objTouchType<br>
objHitMask<br>
objVelX<br>
objVelY<br>
objOamPool<br>
objPlacementIdx<br>
objTypeId<br>
objTimer<br>
objX<br>
objY<br>
objMaxVelX<br>
objMaxVelY<br>
objSolidClass<br>
objSpawnerIdx<br>
objChildIdx<br>
objGfxBase<br>
objVar0<br>
objVar1<br>
objVar2<br>
objVar3<br>
objGfxFrame<br>
objMoveX<br>
objMoveY<br>
objTarget<br>
objFracX<br>
objFracY<br>
objAnimPtr<br>
objAnimWait<br>
objAnimRet<br>
objOamFirst<br>
objOamEnd<br>
objOamCount<br>
objGfxSetIdx<br>
objPrevX<br>
objPrevY<br>
objTouchMask<br>
objParent<br>
objWidth<br>
objHeight<br>
objCullHalfH<br>
objCullHalfW<br>
objTouchSlots<br>
</details>


What's nice about this table is, if I decide to use the same sprites, all of the values should be the same for both players! Furthermore, if I use the same active object table for both players, the sprites will not be a problem. It would take up a lot of space if I made a p2 active table. So, the only thing that needs to change between p1 and p2 OAM is just the OAM coords!

# OAM:
OAM consists of 544 bytes. These make up 2 tables, the low table of 512 bytes, and the high table of 32 bytes.  
Both tables hold 128 sprites; 2 bytes in the low table for each sprite and 2 bits in the high table.
The OAM properties in the low table are:
- the X coordinate
- the Y coordinate
- the source of the first tile of the sprite
- the palette of the sprite
- the sprite priority
- the horizontal and vertical flip flags

The high table only has 2 properties, one bit for each. The first is another X coordinate value and the other is the size.


As I mentioned before, the only things that need to change are the coords. However, while the Vram register can auto-increment by a row or a column, the OAM register can only increment by a word and cannot increment by sprite stride. This means to update the coords of every sprite, I can either write every single one manually, or I have to reupload a full table.  
Doing them manually is slower than a DMA of the whole table. In fact, it is too slow. 
For the DMA, I have 2 options:
### 1:
I could make a duplicate table. I would either have to modify **EVERY SINGLE PLACE** that modifies the main shadow table and update them to write to both shadow tables. Or, I could duplicate the main table every frame and then update the coords. 
Duplicating the main table would use too many cycles.
The other option is **EXTREMELY** tedious.
### 2:
The other option is more reasonable. I use the same shadow table, but right before uploading, I would update the the coords.

# DMA:
The last problem is the DMA channels. They are ALL used for something at one point or another. The original game uses 2, but it is doable with one, at the cost of an additional ldx and stx, or 8 cycles, which is fairly insignificant.  
Because of this, I will use 1 DMA channel. The channel I will use is the old HUD DMA channel. (I might need it for the new hud. If that happens, I will find a different one).  
  
Just looked, I think that keeping that DMA intact will useful for the new hud.  
Off to find another! 
The one ill use: There is a DMA reserved for the Animation Virtual Machine. This would allow an object to perform a custom dma.  I have never seen it used. 
If I were to guess, I would bet they developed the game's engine before level design. If this was the case, it is entirely possible it was added as "we might use this", but never ended up using it. Something that would support this is that the timedoor loop checks it, but it isn't triggered.  
I feel fairly safe using it. It might be used in game, maybe even in-level. If it is in level, It will be a bug that I'll get to find during the playtest. 

# The PLAN:
I will make a new function that runs just after "BuildSpriteOam". This function would do the same logic, but it will store to a different place and will use player 2 camera values instead. 
Then, during the arm IRQ (phase 0), I will swap the coords like I do with my other swap variables. This will be followed by an upload during the main phase. 

Another way I could do this would to store the **player one's** to the swap values, and build the p2 table directly, then swap to p1. 

The biggest concern I have is lag. The game has proved that it will occasionally not get through a step of the main loop... For the second option, if it didn't make it to the OAM update before the IRQ, the table will still contain player 1's data. Because of this, I will probably use the first plan. That way, if it hasn't made it to the OAM steps, it would just use last frame's player 2's sprite coordinates.

## Revision 1:
Actually, I just noticed how the BuildSpriteOam function works. There is some more per object fields that are not in the main table! One of these is a shadow of the sprite data. The BuildSpriteOam function uses this and the coordinates to build an entire table! because of this, we will just make an entire p2 shadow OAM table and upload it during the IRQ. This takes up some more space, but it is much faster. 
