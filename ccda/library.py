"""Creative library. Neutral defaults live here. Everything personal comes from profile.json in your workspace."""
import re, pathlib
STYLES0 = {
 'real': ('Hyperrealistic','Hyper-realistic live-action music video, 35mm anamorphic film, natural skin texture and real fabric, film grain, motivated cinematic lighting.','plastic skin, waxy face, CGI look, extra fingers, warped hands, face drift'),
 'anime': ('TV fight anime','Classic 2D Japanese TV fight anime in exactly the art style of the style picture: thin clean outlines, smooth flat bright cel colors with one simple shadow tone, vivid glowing auras, painted background.','comic book, heavy ink, hatching, halftone, 3D render, photographic, franchise characters'),
 'citypop': ('Anime city-pop','Late-1980s anime city-pop illustration in motion: clean cel shading, soft airbrushed gradients, teal, magenta and warm window light, wet reflections, gentle VHS softness.','3D render, photographic, heavy ink, muddy colors'),
 'riso': ('Risograph','Animated risograph print: three spot inks in fluorescent pink, blue and yellow, visible paper grain, slight misregistration, bold simple shapes, limited animation on twos.','gradients, photographic, 3D render, full color realism'),
 'comic': ('Gritty comic','Gritty hand-inked comic brought to life: heavy black shadows, rough brush texture, limited red and bone palette, halftone, hard side light, snappy pose-to-pose motion.','cute, pastel, glossy, 3D render, photographic, gore'),
 'cartoon': ('Cartoon','Bouncy hand-drawn 2D cartoon: thick rounded outlines, flat candy colors, big squash and stretch, exaggerated expressions, clean simple backgrounds.','realistic, photographic, 3D render, existing cartoon characters'),
}
NEGATIVE0 = 'text, lettering, subtitles, logos, watermark, extra limbs, extra fingers, fused hands, distorted face, changing outfit, duplicate people'
ENVS = {  # id: (name, description, mood light)
 'lake':('Frozen lake','a huge cracked frozen lake at night with black mountains and storm clouds behind','cold rim light'),
 'forest':('Moonlit redwoods','a misty redwood forest clearing at night with a round mossy stone in the middle','one hard shaft of moonlight, blue fog'),
 'cliff':('Moon cliff','a rocky cliff edge at night above an endless sea of pines, an enormous full moon filling the sky','cold blue light with a warm gold rim'),
 'rave':('Rave stage','an outdoor night rave stage with hundreds of raised hands, lasers through fog','magenta and electric-blue lasers, strobes on the beat'),
 'theater':('Empty movie theater','an empty vintage movie theater with red velvet seats and a dusty projector beam','flickering projector light'),
 'pad':('Glowing dance platform','a floating dance platform with four plain glowing floor panels in the clouds at night','panel light from below, bursts on every step'),
 'city':('Neon street','a rain-soaked neon street at night with glowing shopfronts and no readable signs','pink and teal reflections on wet asphalt'),
 'rooftop':('City rooftop','a city rooftop at night with string lights and a wide skyline','warm bulbs against a blue skyline'),
 'highway':('Coastal highway','an open convertible on an empty coastal highway at dusk','low orange sun, long moving shadows'),
 'bedroom':('Cozy apartment','a small cozy apartment bedroom with a wooden dresser, fairy lights and rain on the window','soft lamp light'),
 'kitchen':('Midnight kitchen','a small kitchen at midnight lit by the open fridge and a pendant lamp','warm pendant light, blue window light'),
 'arcade':('Retro arcade','a crowded-looking but empty retro arcade with rows of glowing cabinets and plain screens','cabinet glow in purple and cyan'),
 'diner':('All-night diner','an all-night diner booth by a big window, chrome and teal vinyl','warm tungsten inside, blue night outside'),
 'beach':('Night beach','a wide beach at night with glowing blue surf and a small bonfire','firelight and moonlight'),
 'sky':('Above the clouds','the open sky high above glowing clouds under a gigantic moon','bright rim light, wind'),
 'space':('Star field','deep space above a glowing planet with drifting asteroids','hard starlight, colored nebula glow'),
 'casino':('Ruined casino','a ruined grand casino with a cracked poker table and falling chandeliers','smoky amber light, red strobes'),
 'ring':('Fight arena','a round stone fight arena floating in a storm','lightning flashes'),
 'swamp':('Voodoo swamp','a black swamp at night with candles on twisted roots and hanging bone charms','green fog, candlelight'),
 'graveyard':('Old graveyard','a crooked hillside graveyard under a red moon with thin fog','red moonlight, long shadows'),
 'server':('Server cathedral','an endless cathedral made of humming server racks and cables','cold cyan status lights'),
 'void':('Black void','a bottomless black void with a mirror floor','one hard spotlight'),
 'snow':('Snowy town square','a snowy old-town square at night with a tall lit tree and market lanterns','warm lanterns, falling snow'),
 'candy':('Candy dream world','a pastel dream world of giant sweets, clouds and floating hearts','soft pink daylight'),
 'office':('Fluorescent office','a gray office floor after hours with rows of identical desks','buzzing fluorescent light that turns colored on the drop'),
 'train':('Last train','an empty last train carriage at night with city lights streaking past','moving bars of window light'),
}
# name, words, env, expression, pose, what happens, flags. {A}=the man, {B}=the other lead or, if nobody else is cast, his own reflection
def _x(name, words, env, expr, pose, act, **k): return dict(name=name, words=words, rx=re.compile(r"\b(?:" + words + r")", re.I), env=env, expr=expr, pose=pose, act=act, **k)
LEX = [
 _x('fire','fire|burn|flame|ember|ash|smoke|blaze|ignit','casino','fierce grin','striding forward','{A} walks slowly out of a wall of fire that bends away from him, sparks catching on his jacket'),
 _x('ice','ice|frozen|freez|cold|numb|frost|novocaine','lake','empty stare','standing dead still','frost races across the ground toward {A} and stops at his shoes; he looks at his own hand and slowly closes it'),
 _x('drive','drive|driving|highway|road|exit|car\\b|windows down|lane|mile|gps|parking','highway','easy smile','one hand on the wheel','{A} drives with one arm out of the window, wind in his jacket, lights sliding over the hood'),
 _x('dance','danc|step|feet|stomp|arrow|pad\\b|stream|stamina|combo|sneaker','pad','focused grin','fast footwork','{A} hammers fast alternating steps on the glowing panels, each hit throwing a ring of light'),
 _x('jump','jump|bounce|hands up|crowd|rave|party|louder|bass|speaker|drop','rave','wide shout','arm thrown to the sky','{A} jumps at the front of the stage as the whole crowd lands on the beat with him'),
 _x('moon','moon|night|midnight|star','rooftop','quiet wonder','looking up','{A} leans on the edge under a huge low moon while the city lights pulse in time below'),
 _x('kiss','kiss|lips|mouth on','rooftop','soft smile','leaning in close','{A} and {B} lean in slowly until their foreheads touch, light flaring behind them'),
 _x('heart','heart|pulse|beat(?:s|ing)?\\b|love','rooftop','open and warm','hand on his chest','a glowing heartbeat line runs from {A} through the air to {B} and both light up'),
 _x('home','home|house|apartment|door|key|drawer|couch|bed\\b|room|address|move in|dresser','bedroom','nervous smile','holding something out','{A} opens a drawer that is completely empty and steps back proudly, as if unveiling a prize'),
 _x('coffee','coffee|kitchen|breakfast|cook|pancake|fridge|snack|pizza|fries','kitchen','sleepy laugh','leaning on the counter','{A} slides a mug across the counter and it stops exactly in front of {B}',comedy=1),
 _x('phone','phone|text|call|ring|message|screen|scroll|post|feed|notif','train','uneasy','lit by the phone','{A} stares at a blank glowing phone in the dark while the world outside streaks past'),
 _x('game','game|player|level|boss|respawn|healer|heal\\b|co-?op|controller|loot|lag|quest|save point|hp\\b|tank|aggro|raid|party up','arcade','competitive smirk','elbow to elbow','{A} and {B} mash side by side at a cabinet until light bursts out of it and pulls them inside',comedy=1),
 _x('fight','fight|punch|swing|war|battle|kill|blood|enemy|revenge|knock|hit me|beat you','ring','snarl','lunging punch','{A} blurs forward through a rain of energy blasts and lands one punch that splits the clouds'),
 _x('fly','fly|flying|sky|wing|cloud|float|higher|lift','sky','fearless joy','arms spread','{A} bursts up through the cloud layer trailing light and hangs weightless in front of the moon'),
 _x('fall','fall|falling|drown|sink|under|bottom|crash|collapse','void','eyes open, blank','falling backward','{A} falls backward through black space, small lights streaking up past him, and lands without a sound'),
 _x('rain','rain|storm|thunder|lightning|flood','city','jaw set','walking into the rain','{A} walks through the downpour without hurrying and every streetlight flickers on as he passes'),
 _x('mirror','mirror|reflect|myself|the real me|face\\b|mask|pretend|fake|acting|play(?:ing)? along','void','guarded','face to face with himself','{A} faces his reflection in the mirror floor; the reflection moves half a beat late, then smiles first'),
 _x('run','run|running|chase|race|fast|speed|escape','city','locked in','full sprint','{A} sprints down the wet street as neon smears into speed lines behind him'),
 _x('scream','scream|loud|yell|shout|voice|mic\\b|sing','rave','roaring','bent over the mic','{A} screams into a hanging microphone and the sound visibly bends the light around him'),
 _x('chain','chain|cage|trap|lock|string|puppet|control|leash|prison','ring','defiant','straining upward','glowing strings hold {A} by the wrists; he pulls once and they snap one by one'),
 _x('ghost','ghost|haunt|dead|grave|bone|skull|demon|devil|hell|ritual|voodoo|witch|curse|spell|spirit|hex','graveyard','cold smile','rising slowly','candles light themselves around {A} and long shadows with horns stand up behind him'),
 _x('swamp','swamp|gris|marrow|root|snake|crow|raven|altar','swamp','half-lidded','stirring the water','{A} drags one finger through black water and glowing rings spread out under hanging bone charms'),
 _x('money','money|cash|rich|broke|dollar|bill|credit|pay|sold|contract|industry|sign(?:ed)? to','office','unimpressed','feet on the desk','{A} leans back at a gray desk while blank contracts rain from the ceiling like confetti',comedy=1),
 _x('hater','hater|critic|troll|comment|ratio|clown|cry|gatekeep|basement|anonymous','arcade','amused','slow clap','{A} eats popcorn in front of a wall of angry blank screens that short out one after another',comedy=1),
 _x('robot','robot|machine|ai\\b|code|algorithm|server|virus|glitch|static|signal|system|wired','server','curious','hand on the glass','cables light up toward {A} one row at a time until the whole cathedral of machines breathes with the beat'),
 _x('beach','beach|ocean|sea\\b|wave|sand|tide|summer|sun\\b|sunshine','beach','laughing','running at the surf','{A} and {B} race into glowing blue surf and every splash hangs in the air for a beat'),
 _x('morning','morning|sunrise|dawn|daylight|tomorrow|wake','rooftop','relieved','watching the sun','the first sunlight crosses the rooftops and reaches {A}, who finally exhales'),
 _x('movie','movie|film|scene|credits|popcorn|rewind|the end','theater','grinning','feet up','{A} and {B} share one bucket of popcorn while the projector throws their own story on the wall',comedy=1),
 _x('snow','snow|christmas|santa|reindeer|sleigh|gift|mistletoe|elf|chimney|coal','snow','mischievous','sliding on ice','{A} skids across the icy square hugging a giant present and stops nose to nose with a snowman',comedy=1),
 _x('candy','sugar|candy|sweet|cupcake|honey|cute|kawaii|bunny|bubble|cherry','candy','delighted','bouncing','{A} bounces across giant marshmallows as candy rains down on every kick',comedy=1),
 _x('cry','tear|crying|hurt|pain|broken|sorry|miss you|lonely|alone|goodbye|leave|left me','train','holding it in','forehead on the window','{A} rests his head on the train window; his reflection looks up before he does'),
 _x('crown','crown|king|queen|princess|throne|royal','cliff','proud','back to back','{A} and {B} stand back to back on the cliff as light gathers into two crowns above them'),
 _x('wolf','wolf|howl|pack\\b|beast|bite|fang|meat|steak|animal|hunt','forest','feral grin','crouched to leap','{A} drops into a crouch and a giant wolf made of light rises out of his back and howls'),
 _x('food','taco|burger|chicken|noodle|dinner|table for|waiter|menu|diner|milkshake','diner','goofy','leaning over the table','{A} and {B} duel over the last fry with two forks, sparks flying',comedy=1),
 _x('space','space|galaxy|planet|orbit|gravity|rocket|alien|universe|star ?dust','space','awe','drifting','{A} drifts above a glowing planet and catches a passing star in one hand'),
 _x('letter','letter|pencil|written|write|page|book|story|word','kitchen','thoughtful','bent over the page','{A} writes one line, crosses it out, and the pencil strokes lift off the page and circle the room'),
 _x('work','work|clock|shift|boss man|monday|office|grind','office','deadpan','at the desk','{A} stamps blank paper in perfect time until the whole office starts to bounce',comedy=1),
 _x('gun','gun|shoot|bullet|trigger|target','ring','ice cold','one hand raised','a storm of glowing darts flies at {A}; he raises one hand and they stop in the air'),
 _x('hold','hold|hug|arms|together|us\\b|side by side|two of us|never let','rooftop','safe','arms around each other','{A} and {B} hold on to each other while the camera circles and the lights blur into rings'),
 _x('choose','choice|choose|decide|maybe|either|both|wait|stay|yes\\b','diner','hopeful','hand open on the table','{A} puts his open hand on the table between them and waits; after a beat {B} takes it'),
]

LEAD0 = dict(name='Lead artist', noun='the singer', pronoun='he', drawn='the singer', real='the singer, exactly the same face and build as in the photo', drawn_only=False, always='', avoid='', refs=dict(drawn=[], real=[]))
MODELS0 = {'clip': dict(tool='AI Video', model='Seedance 2.5', mode='Omni reference', aspect='16:9', resolution='720P', require_free=True), 'look': dict(tool='AI Image', model='Seedream 5.5', mode='references', aspect='16:9', resolution='1920x1080', images=3, require_free=True)}
DEFAULT = dict(artist='', credit='', lead='lead', partner=None, double=None, characters={}, main_style='auto', realistic=True, action_style='anime', styles={}, models={}, style_refs={}, require_refs=False, refs_dir='refs',
    pins=[], released={}, ready={}, album_relevance={}, cast_rules=[], places_ready={}, broll=[], preloaded={}, genre_filter='', priority_genres=[], credit_suffixes=[], same_song_albums=[], prefer_title={}, verified_note='', catalog_listed=None, lexicon_extra={}, suno_downloader='', suno_data='', videoforge_jobs='')

def use(profile=None, workspace='.'):
    """Load a profile. Called once at start and again after every change on the Settings page."""
    g = globals(); p = {**DEFAULT, **(profile or {})}; g['P'] = p; g['WORK'] = pathlib.Path(workspace)
    g['STYLES'] = {**STYLES0, **{k: tuple(v) for k, v in p['styles'].items()}}
    if p['action_style'] != 'anime': g['STYLES'].pop('anime', None)
    g['ACTION'] = p['action_style']; g['LEAD'] = p['lead']; g['PARTNER'] = p['partner']; g['DOUBLE'] = p['double']
    ch = {k: {**LEAD0, 'name': k, **v} for k, v in p['characters'].items()}; ch.setdefault(p['lead'], dict(LEAD0, name=p['artist'] or LEAD0['name'])); g['CHARACTERS'] = ch
    g['NEGATIVE'] = ', '.join([NEGATIVE0] + sorted({c['avoid'] for c in ch.values() if c['avoid']}))
    g['MODELS'] = {k: {**MODELS0[k], **p['models'].get(k, {})} for k in MODELS0}
    g['PACK'] = p['refs_dir']; g['ENV_ASSETS'] = p['places_ready']; g['HAVE_ENVS'] = set(p['places_ready']); g['BROLL'] = [tuple(b) for b in p['broll']]
    for h in LEX: x = p['lexicon_extra'].get(h['name']); h['rx'] = re.compile(r"\b(?:" + h['words'] + ('|' + x if x else '') + r")", re.I)
    g['TWIN_FIRST'] = {n for m in p['preloaded'].values() for n in m}

def exists(path): q = pathlib.Path(path); return (q if q.is_absolute() else WORK / q).exists()
def collab_cast(s):
    a = ' '.join(s['albums']) + ' ' + s['title']
    return next((r['cast'] for r in P['cast_rules'] if re.search(r['match'], a, re.I) and r['cast'] in CHARACTERS), None)
def others(cast): return [c for c in cast if c != LEAD]
PRON = {'she': {'he':'she','his':'her','him':'her','himself':'herself'}, 'they': {'he':'they','his':'their','him':'them','himself':'themselves'}}
def pronouns(text, who='he'):
    m = PRON.get(who)
    return re.sub(r'\b(he|his|him|himself)\b', lambda x: m[x[0].lower()].capitalize() if x[0][0].isupper() else m[x[0]], text, flags=re.I) if m else text
def lexicon_hits(text):
    body = re.sub(r'\[[^\]]*\]', ' ', text)
    return [h for h in LEX if h['rx'].search(body)]

use()
