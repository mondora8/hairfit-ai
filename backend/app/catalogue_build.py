"""Source of truth for the men's catalogue. Run `python -m app.catalogue_build` to regenerate data/hairstyles.json.

Fit numbers (0-1) are editorial barbering judgements, not measurements. They are plain data so a barber can
review and change them without touching the recommendation engine.
"""
import json
from pathlib import Path

SHAPES = ["oval", "round", "square", "oblong", "heart", "diamond", "triangle"]
TEXTURES = ["straight", "wavy", "curly", "coily"]
STYLES = []


def add(name, cat, desc, fade, top, sides, shapes, tex, need, geo, hairline, maint, weeks, routine, products, barber, tags, prompt, slug=None, receding=0.6):
    """fade=(type,height); top/sides in mm (min,max); shapes/tex in SHAPES/TEXTURES order;
    need=(min current top mm for a good cut today); geo=(added height, side width, fringe) 0-1."""
    STYLES.append(dict(
        slug=slug or name.lower().replace(" ", "-"), name=name, audience="men", category=cat, description=desc,
        fade_type=fade[0], fade_height=fade[1], top_mm=list(top), sides_mm=list(sides),
        face_shapes=dict(zip(SHAPES, shapes)), textures=dict(zip(TEXTURES, tex)), min_length_mm=need,
        geometry=dict(height=geo[0], width=geo[1], fringe=geo[2]),
        hairline_note=hairline, receding_fit=receding, maintenance=maint, visit_weeks=list(weeks),
        routine=routine, products=products, barber_instructions=barber, tags=tags, prompt=prompt))


F, M, A, C = "fade", "modern", "afro", "classic"
# ------------------------------------------------------------------ fades
add("Low Taper Fade", F, "Length stays full through the sides and only fades out in the last inch above the ear and neckline.",
    ("taper", "low"), (30, 70), (6, 16), (1, .7, .8, .8, .85, .9, .7), (.9, .95, .95, .9), 25, (.45, .5, .25),
    "Leaves the temple area full, so an uneven hairline stays soft.", "low", (3, 5), "Work a pea of product through towel-dried hair and push it into place.",
    ["matte cream", "light curl cream for curls"], "Low taper: start the fade just above the ear and at the nape only. Keep the sides scissor-length above that and blend, no hard line.",
    ["professional", "low-maintenance", "longer-top"], "a low taper fade: hair kept fuller on top and sides, tapering to skin only just above the ears and at the nape", receding=.7)
add("Mid Fade", F, "The blend starts halfway up the side, giving clear contrast without exposing the whole head shape.",
    ("fade", "mid"), (25, 60), (1, 9), (1, .85, .9, .6, .75, .7, .7), (.95, .95, .9, .9), 20, (.5, .25, .2),
    "Tidies the temples; ask for the corner to be left natural if it is receding.", "medium", (2, 3), "Blow-dry upward for a minute, then finish with matte paste.",
    ["matte paste"], "Mid fade: start the blend level with the temple, 0.5 at the bottom up to a 3 guard, then blend into the top.",
    ["professional", "trendy", "short"], "a mid fade: sides blending from near-skin at the ear to short hair at temple height, with a neat short-to-medium top")
add("High Fade", F, "The sides are taken down close to the top corner for a strong, high-contrast outline.",
    ("fade", "high"), (20, 60), (0, 6), (.9, 1, .75, .35, .55, .45, .6), (.9, .9, .95, .95), 15, (.6, .08, .15),
    "Removes thin temple corners entirely, which can look cleaner than leaving them.", "high", (1, 2), "Style the top with a little paste; the sides need nothing but regular visits.",
    ["matte clay"], "High fade: take the blend up to just below the parietal ridge. Keep the top corner square.",
    ["trendy", "short"], "a high fade: sides cut very close all the way up to near the top of the head, strong contrast with the top", receding=.75)
add("Skin Fade", F, "Fades to bare skin at the bottom with a smooth gradient into the top. Crisp when fresh.",
    ("skin", "mid"), (20, 60), (0, 7), (.95, .9, .9, .5, .7, .6, .65), (.95, .95, .95, .95), 15, (.5, .15, .2),
    "The clean skin edge draws attention to the outline, so keep the hairline natural if it is uneven.", "high", (1, 2), "Moisturise the faded skin and style the top as usual.",
    ["matte paste", "light moisturiser"], "Skin fade: foil or zero at the bottom, no visible line, blended to a 2 guard at the temple and into the top.",
    ["trendy", "short"], "a skin fade: bare skin around the ears and nape with a seamless gradient up into a short textured top")
add("Burst Fade", F, "The fade curves around the ear in a semicircle and leaves length at the back.",
    ("burst", "mid"), (25, 70), (0, 10), (.9, .85, .8, .6, .8, .7, .7), (.75, .85, 1, 1), 25, (.6, .25, .2),
    "Works with most hairlines because the front corner is left alone.", "high", (2, 3), "Refresh texture on top with a sponge or curl cream.",
    ["curl cream", "hair sponge"], "Burst fade: arc the fade around the ear only, skin at the centre, and leave the nape longer.",
    ["trendy"], "a burst fade: a semicircular fade radiating around each ear, with fuller hair on top and down the back")
add("Drop Fade", F, "The fade line drops behind the ear, following the natural curve of the head.",
    ("drop", "mid"), (20, 60), (0, 8), (.95, .85, .9, .65, .75, .75, .7), (.9, .9, .95, 1), 15, (.5, .22, .2),
    "Keeps fullness at the back of the crown.", "high", (2, 3), "Light styling cream or waves pomade on top.",
    ["styling cream"], "Drop fade: start mid at the temple and let the line drop behind the ear to a low nape.",
    ["trendy", "short"], "a drop fade: the fade line arcs down behind the ear, with a short neat top")
add("Temple Fade", F, "A small, precise fade at the temples and sideburns. The rest of the cut keeps its length.",
    ("temple", "low"), (25, 70), (8, 18), (.95, .65, .75, .8, .8, .85, .65), (.7, .8, .95, 1), 20, (.4, .55, .2),
    "The edge at the temple is the feature, so it suits a strong hairline best.", "medium", (2, 3), "Keep curls moisturised and the front edge brushed.",
    ["curl cream", "edge brush"], "Temple fade only: fade the sideburn and temple corner to skin over about an inch. Leave the sides full.",
    ["professional", "longer-top"], "a temple fade (temp fade): only the temples and sideburns faded to skin, crisp front edges, fuller hair elsewhere", receding=.3)
add("Bald Fade", F, "Shaved clean around the sides and back, blending into a very short top.",
    ("bald", "high"), (6, 25), (0, 4), (.95, .8, .9, .55, .6, .55, .6), (.9, .9, .95, 1), 6, (.2, .02, .05),
    "One of the better options for a receding hairline because it lowers the contrast.", "high", (1, 2), "Almost none. Moisturise the scalp and use SPF outdoors.",
    ["scalp moisturiser", "SPF"], "Bald fade: razor the bottom, high blend into a 2 or 3 on top.",
    ["short", "low-maintenance"], "a bald fade: razor-clean sides and back blending high into a very short cropped top", receding=.95)
# ------------------------------------------------------------------ modern
add("Textured Crop", M, "Short, choppy layers pushed forward over a faded side. Easy to wear and forgiving.",
    ("fade", "mid"), (25, 50), (1, 9), (.95, .65, .85, .95, .85, .85, .7), (1, 1, .75, .3), 25, (.3, .2, .65),
    "The forward fringe softens a high or receding hairline.", "low", (3, 4), "Rough-dry forward, then scrunch in matte clay.",
    ["matte clay", "sea salt spray"], "Textured crop: point-cut the top to 3-4 cm, choppy fringe above the brows, mid fade on the sides.",
    ["trendy", "low-maintenance", "short"], "a textured crop: short choppy matte layers brushed forward to a broken fringe, mid-faded sides", receding=.9)
add("French Crop", M, "A blunt, short fringe over tight sides. Cleaner and more graphic than the textured crop.",
    ("fade", "mid"), (15, 35), (1, 8), (.9, .5, .75, 1, .8, .85, .65), (1, .95, .7, .5), 18, (.15, .2, .8),
    "Covers the front hairline, so it is a strong choice for recession at the corners.", "low", (3, 4), "Comb forward. A little matte powder is enough.",
    ["matte powder"], "French crop: 2 cm on top, straight fringe across the upper forehead, 1 to 2 guard faded sides.",
    ["low-maintenance", "short", "professional"], "a French crop: very short top combed forward with a straight blunt fringe high on the forehead, tightly faded sides", receding=.95)
add("Modern Quiff", M, "Volume lifted up and back from the front, with neatly tapered sides.",
    ("taper", "mid"), (60, 100), (6, 14), (1, .95, .85, .35, .6, .7, .8), (.95, 1, .7, .15), 60, (.9, .3, 0),
    "Shows the whole hairline, so it needs reasonable density at the front.", "high", (3, 4), "Blow-dry the front up and back with a round brush, then set with a medium-hold product.",
    ["pre-styler", "matte clay", "hairspray"], "Modern quiff: 7-9 cm at the front, shorter through the crown, tapered sides, no disconnection.",
    ["professional", "trendy", "longer-top"], "a modern quiff: voluminous hair swept up and back from the forehead, tapered sides", receding=.3)
add("Slick Back", M, "Longer top combed straight back with a smooth finish.",
    ("taper", "low"), (80, 130), (9, 25), (1, .65, .9, .55, .55, .7, .75), (1, .9, .4, .1), 80, (.4, .4, 0),
    "Exposes the hairline fully; a deep recession will be visible.", "medium", (4, 6), "Comb pomade through damp hair, straight back, and let it dry.",
    ["water-based pomade", "comb"], "Slick back: leave 10 cm or more on top, tapered sides, enough weight at the crown to lie flat.",
    ["professional", "longer-top"], "a slick back: medium-length hair combed smoothly straight back from the forehead with slight sheen, tapered sides", receding=.25)
add("Curly Fringe", M, "Natural curls left long at the front over a clean fade.",
    ("fade", "mid"), (60, 110), (1, 10), (.9, .55, .8, 1, .85, .9, .7), (.1, .55, 1, .6), 55, (.45, .2, .85),
    "Curls falling forward disguise a high forehead or uneven corners.", "medium", (3, 5), "Curl cream on wet hair, diffuse or air-dry, and don't brush it out.",
    ["curl cream", "diffuser"], "Curly fringe: cut the curls dry, keep the front longest, mid fade on the sides.",
    ["trendy", "longer-top"], "a curly fringe: defined natural curls on top falling onto the forehead, mid-faded sides", receding=.85)
add("Caesar Cut", M, "One short length all over the top with a small, straight fringe.",
    ("taper", "low"), (10, 22), (5, 12), (.9, .5, .8, .95, .75, .8, .65), (1, .9, .7, .7), 10, (.08, .35, .7),
    "Designed around a high hairline and still one of the best choices for it.", "low", (3, 5), "Brush forward. No product needed.",
    ["light matte cream"], "Caesar: 4 to 6 guard on top brushed forward, fringe cut straight, sides a guard or two shorter.",
    ["low-maintenance", "short", "professional"], "a Caesar cut: uniform short hair with a small straight horizontal fringe", receding=1)
add("Undercut", M, "One short length on the sides with a clear step up to a long top.",
    ("undercut", "high"), (80, 130), (3, 9), (.95, .85, .75, .35, .6, .55, .65), (1, .95, .7, .25), 75, (.65, .08, .1),
    "Needs density at the front if worn back; can be worn forward instead.", "medium", (3, 4), "Blow-dry and set with clay, either back or to the side.",
    ["matte clay"], "Undercut: single guard (2 or 3) on the sides up to the ridge, disconnected from a 10 cm top.",
    ["trendy", "longer-top"], "a disconnected undercut: uniformly short sides with a sharp step to long hair on top swept back", receding=.35)
add("Pompadour", M, "High, rounded volume rolled back from the forehead.",
    ("taper", "mid"), (90, 140), (6, 14), (.95, .95, .85, .2, .5, .6, .8), (1, .9, .45, .15), 90, (1, .3, 0),
    "Asks for a strong, dense front hairline.", "high", (2, 4), "Blow-dry over a round brush and set with pomade. Expect ten minutes a day.",
    ["pomade", "round brush", "hairspray"], "Pompadour: 10-13 cm at the front graduating shorter to the crown, tapered sides.",
    ["longer-top", "professional"], "a pompadour: high rounded volume rolled up and back from the forehead, polished finish, tapered sides", receding=.1)
add("Comb Over", M, "Top swept to one side over a fade, with or without a defined part.",
    ("fade", "low"), (50, 90), (2, 12), (1, .85, .95, .6, .75, .75, .8), (1, .95, .5, .15), 45, (.5, .3, .15),
    "Sweeping across can hide one recessed corner. Avoid it as cover for wide thinning.", "medium", (3, 4), "Part on damp hair, comb across, finish with light pomade.",
    ["light pomade", "comb"], "Comb over: 6-8 cm on top, natural part, low fade. Hard part only if I ask.",
    ["professional", "longer-top"], "a comb over fade: hair on top combed neatly across to one side from a natural side part, low fade", receding=.5)
add("Ivy League", M, "A longer crew cut with just enough at the front to part.",
    ("taper", "low"), (25, 45), (6, 12), (1, .75, .95, .8, .8, .8, .8), (1, .95, .55, .3), 25, (.3, .4, .15),
    "Short enough that mild recession looks deliberate.", "low", (3, 5), "Side-sweep the front with a little cream.",
    ["light cream"], "Ivy League: 3-4 cm at the front tapering shorter to the crown, scissor-tapered sides.",
    ["professional", "low-maintenance", "short"], "an Ivy League haircut: short tapered classic cut with slightly longer front side-swept", receding=.7)
# ------------------------------------------------------------------ afro / natural
add("Short Afro", A, "Even, rounded natural shape kept close to the head.",
    ("none", "none"), (15, 40), (12, 30), (1, .6, .75, .8, .85, .95, .8), (0, 0, .45, 1), 15, (.4, .7, .1),
    "A soft natural front edge avoids drawing a line where hair is thinner.", "low", (3, 5), "Moisturise, pick out lightly, pat into shape.",
    ["leave-in conditioner", "afro pick"], "Short afro: shape it round and even at 2-3 cm with clippers over comb. Light edge-up only.",
    ["low-maintenance", "short", "professional"], "a short afro: evenly rounded, dense natural coily hair close to the head", receding=.6)
add("Afro Taper", A, "Full natural top with tapered temples and nape.",
    ("taper", "low"), (30, 80), (3, 20), (1, .8, .85, .7, .85, .9, .75), (0, 0, .6, 1), 30, (.65, .45, .1),
    "Tapered temples clean up thinner corners while the top keeps fullness.", "medium", (2, 4), "Leave-in and curl cream, define with a sponge or fingers.",
    ["leave-in conditioner", "curl sponge"], "Afro taper: keep 4-6 cm on top rounded, low taper at temples and nape.",
    ["professional", "trendy", "longer-top"], "an afro taper: fuller rounded natural afro on top with tapered temples and nape", receding=.6)
add("High Top Fade", A, "Flat, sculpted height with tight sides.",
    ("fade", "high"), (60, 120), (0, 6), (.85, 1, .75, .15, .5, .5, .65), (0, 0, .4, 1), 55, (1, .05, .05),
    "The square front corners rely on a full hairline.", "high", (1, 2), "Pick out, then pat the top level. Expect frequent shape-ups.",
    ["afro pick", "holding spray"], "High top: flat, level top at 7 cm or more with square corners, high skin fade.",
    ["trendy", "longer-top"], "a high top fade: tall flat-topped sculpted natural hair with square corners, high skin-faded sides", receding=.15)
add("Sponge Twists", A, "Small, defined coils made with a curl sponge, usually over a fade.",
    ("fade", "mid"), (20, 50), (0, 8), (.95, .85, .85, .7, .85, .85, .7), (0, .05, .6, 1), 18, (.45, .2, .2),
    "Texture at the front softens an uneven edge.", "medium", (2, 3), "Dampen, apply curl cream, rotate the sponge for five minutes.",
    ["curl sponge", "curl cream"], "Mid drop fade with 3 cm left on top for sponge twists. Clean edge-up.",
    ["trendy", "short", "low-maintenance"], "sponge twists: small defined coils on top made with a curl sponge, mid-faded sides", receding=.65)
add("360 Waves", A, "Very short hair trained into ripples that circle the crown.",
    ("taper", "low"), (3, 10), (2, 7), (1, .7, .95, .75, .7, .7, .75), (0, 0, .35, 1), 3, (.03, .3, .05),
    "A sharp front edge is part of the look; keep it natural if it is receding.", "medium", (2, 3), "Brush daily, wave pomade, and a durag at night. Waves take weeks of brushing to form.",
    ["wave pomade", "medium brush", "durag"], "Waves: 1.5 to 2 guard with the grain, low taper, crisp line-up. Don't cut against the grain.",
    ["short", "professional"], "360 waves: very short natural hair with concentric ripple waves radiating from the crown, crisp line-up, low taper", slug="360-waves", receding=.45)
add("Short Locs", A, "Locs kept around ear length or shorter, worn free.",
    ("none", "none"), (50, 120), (40, 100), (.95, .6, .75, .75, .9, .9, .65), (0, .1, .6, 1), 40, (.5, .7, .45),
    "Avoid tight retwists at the front, which pull on the hairline.", "medium", (4, 6), "Wash, retwist every four to six weeks, oil the scalp lightly.",
    ["loc gel", "light scalp oil"], "Starter or short locs: medium parts, tidy the nape, light edge only. Keep front tension low.",
    ["longer-top"], "short locs: neat medium-width dreadlocks around ear length, worn loose", receding=.4)
add("Dreadlock Fade", A, "Locs on top with faded sides.",
    ("fade", "mid"), (80, 200), (0, 8), (.95, .85, .8, .6, .75, .7, .65), (0, .1, .6, 1), 75, (.7, .15, .4),
    "Keep the front locs loose to protect the hairline.", "medium", (2, 4), "Retwist every four to six weeks and refresh the fade every two or three.",
    ["loc gel", "light scalp oil"], "Keep the locs on top, section cleanly at the ridge, mid skin fade on the sides and back.",
    ["trendy", "longer-top"], "a dreadlock fade: dreadlocks on top falling to the side, clean mid skin-faded sides", receding=.4)
add("Cornrows", A, "Braids worked flat to the scalp in straight or curved rows.",
    ("none", "none"), (60, 200), (50, 200), (1, .7, .85, .6, .7, .75, .7), (.05, .25, .8, 1), 60, (.05, .3, 0),
    "Pulls the hair back and shows the full edge; ask for low tension.", "medium", (2, 4), "Wrap at night, oil the scalp, and take them out after two to four weeks.",
    ["scalp oil", "braid foam"], "Braider: six to eight straight-back cornrows, medium size, low tension at the edges.",
    ["low-maintenance", "trendy"], "cornrows: neat straight-back braids flat to the scalp with clean parts", receding=.2)
add("Box Braids", A, "Individual braids from square parts, worn loose or tied.",
    ("none", "none"), (80, 250), (60, 250), (.95, .6, .75, .7, .9, .95, .65), (.05, .3, .85, 1), 75, (.4, .65, .35),
    "Weight pulls on the front, so keep braids there small and light.", "medium", (4, 6), "Wrap at night and moisturise the scalp. Rest the hair between sets.",
    ["braid foam", "scalp oil"], "Braider: medium box braids to jaw length, square parts, low tension at the front.",
    ["trendy", "longer-top"], "men's box braids: individual medium braids with square parts, hanging to around jaw length", receding=.2)
add("Twists", A, "Two-strand twists with defined, rope-like texture.",
    ("taper", "low"), (40, 100), (5, 40), (.95, .75, .8, .75, .9, .9, .7), (0, .1, .75, 1), 38, (.55, .45, .35),
    "Falls forward easily, which softens a high hairline.", "medium", (3, 5), "Twist on damp hair with cream or gel. Lasts two to four weeks.",
    ["twisting cream", "satin cap"], "Two-strand twists on top, 5-7 cm, with a low taper at temples and nape.",
    ["trendy", "longer-top"], "two-strand twists: defined rope-like medium-length twists on top with a low taper", receding=.65)
add("Burst Fade Mohawk", A, "A curved burst around the ear leaves a wide strip from front to nape. Also called the South of France.",
    ("burst", "high"), (30, 80), (0, 6), (.85, .95, .75, .35, .65, .55, .65), (.4, .6, .95, 1), 28, (.8, .1, .2),
    "The strip needs a solid front centre; temples don't matter much.", "high", (2, 3), "Define the strip with curl cream or a sponge.",
    ["curl cream", "hair sponge"], "Burst fade mohawk: skin burst around the ears, strip kept wide to the nape, 5 cm on top.",
    ["trendy", "longer-top"], "a burst fade mohawk (South of France): textured strip from front to nape with burst-faded sides around the ears", receding=.6)
# ------------------------------------------------------------------ classic
add("Crew Cut", C, "Short on top, slightly longer at the front, tapered on the sides.",
    ("taper", "mid"), (12, 28), (3, 9), (1, .75, 1, .75, .7, .7, .75), (1, .95, .7, .7), 12, (.25, .25, .1),
    "Low contrast makes mild recession hard to notice.", "low", (3, 4), "Towel-dry and go.",
    ["light matte cream"], "Crew cut: 5 to 7 guard at the front, shorter at the crown, tapered 2 to 3 guard sides.",
    ["low-maintenance", "short", "professional"], "a crew cut: short tapered sides, short top slightly longer at the front", receding=.85)
add("Buzz Cut", C, "One guard all over. Nothing to style.",
    ("none", "none"), (2, 9), (2, 9), (1, .55, 1, .65, .55, .6, .6), (.95, .95, .95, 1), 2, (.02, .15, 0),
    "Evens out thinning and recession better than any longer style.", "low", (1, 3), "None. SPF on the scalp outdoors.",
    ["SPF"], "Buzz: 2 or 3 guard all over, tapered neckline, natural front.",
    ["low-maintenance", "short"], "a buzz cut: uniformly very short clipped hair all over", receding=1)
add("Side Part", C, "A defined part with the top combed across. Reliable in any formal setting.",
    ("taper", "low"), (50, 90), (9, 22), (1, .75, .9, .75, .85, .85, .8), (1, .95, .45, .1), 45, (.4, .5, .15),
    "Part on the stronger side if one corner sits higher.", "medium", (3, 5), "Part while damp, comb over, finish with cream or pomade.",
    ["cream pomade", "comb"], "Side part: 6-7 cm on top, scissor-cut tapered sides, follow my natural part.",
    ["professional", "longer-top"], "a classic side part: hair neatly parted at the side and combed across, scissor-tapered sides", receding=.5)
add("Classic Taper", C, "Gradual scissor taper with a natural, balanced outline.",
    ("taper", "low"), (40, 70), (9, 25), (1, .7, .85, .9, .85, .9, .75), (1, 1, .8, .5), 38, (.4, .55, .2),
    "Keeps weight around the temples, which hides mild unevenness.", "low", (4, 6), "Finger-style with light cream.",
    ["light cream"], "Classic taper: scissor-cut, 5 cm on top, gradually shorter to a tapered nape. No clipper line.",
    ["professional", "low-maintenance", "longer-top"], "a classic scissor taper: medium-short natural hair gradually tapering at sides and nape", receding=.65)
add("Short Back and Sides", C, "Clipped back and sides with a longer, simple top.",
    ("taper", "mid"), (30, 60), (3, 12), (1, .85, .95, .7, .75, .75, .75), (1, .95, .75, .5), 28, (.45, .28, .2),
    "The top can be worn forward or across to suit the hairline.", "low", (3, 5), "A little paste, any direction.",
    ["matte paste"], "Short back and sides: 2 to 3 guard, tapered neckline, 4-5 cm on top, blended.",
    ["professional", "low-maintenance", "short"], "a short back and sides: neatly clipped sides and back, medium-short top", receding=.75)

if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "data" / "hairstyles.json"
    out.write_text(json.dumps(STYLES, indent=1))
    print(len(STYLES), "styles")
