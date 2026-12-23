# Props — element (one object) and props board (many objects on one sheet)

Two kinds of sheet: one object per sheet (element), or many minor objects on one sheet (props board).

## When to register
- Element = **one handheld object**. A floor pattern or paint marks on a wall belong to the location or the scene.
- Register it when the object is reused across scenes, or when its identity matters to the action. Ordinary background items stay in the location/scene text.
- **A motif (signature device) is always an element**: an object that changes state with the story. Earlier steps often miss it and the animal ⇒ say so explicitly (LC-13; C1 issue #3: a plaid shirt in 29/34 scenes was registered as wardrobe with no wearer ⇒ no sheet).
- Worn items are wardrobe, unless they are held or set down as a separate object.
- The props cap is a rough guide, not a block (MA-14, MC-02). On the CLI every sheet is one paid run (MC-23). That is why there are two kinds of sheet:
  - **a separate element** for motifs and important objects;
  - **one props board** for the remaining minor objects (one draw, one ref slot).

## Element — `sheet_layout` (fill in the braces)
> One object shown three ways side by side on a seamless neutral backdrop, like a page from a props inventory {photograph | sheet}; three panels across, each as tall as the image. Panel 01, left, {NAME}: the whole object at three-quarter view. Panel 02, centre, {SIDE or REAR}: the angle that shows {what panel 01 cannot}. Panel 03, right, CLOSE-UP: a big crop of its {material, markings, fastenings or controls}, large enough to read. Next to panel 01, its longest measurement in centimetres. Shape, proportions, material, colour, wear and markings are the same in all three panels, and no other object appears. Captions give only the panel number and name.

- Replace every brace with concrete words. For a symmetric object drop the redundant opposite view, pick a view that reveals new shape.
- The brief names several **states of the object itself** (open/closed, folded/unfolded, whole/broken) ⇒ add one panel per state after panel 01, keeping the hinges, number of parts, proportions.
- An object that is hung, held or draped over a chair is a **placement**, not a state. Placement belongs to the scene.

## Element — `description`
1. What the object is, how big (hand-sized, waist-high…), with the longest dimension if the brief gives it.
2. Shape and proportions of the parts.
3. Material, colour, surface.
4. Construction: joins, hinges, buttons, knobs.
5. Marks: engravings, stamps, labels, wear specific to this one.
6. Condition: worn, broken, patched.

Do not say who uses it, how it moves, what it symbolises. Text on the object only when the exact wording is given; otherwise blurred or turned away. The script adds OBJECT_TEXT.

## Props board
- In assets.json: one `kind: props_board` entry with `objects: [{name, description}]`. The script inserts the props-board layout: one row per object (3/4 · side/rear · large close crop), length × width written in cm, only the named objects drawn.
- Natural objects (flowers, leaves, stones) keep an uneven shape, no plastic surface.
- The concept palette applies only to made things (paint, fabric, plastic, glaze); natural objects keep their true colour. Say so in the description if needed.
- No hands or person holding things for scale; the cm figures are the only ruler.

## Review checks
- The motif has the right colour and pattern, as in the concept image.
- Plausible cm figures.
- No invented text on the objects.
- No human hands.
- Board: every object present, no extra objects.
