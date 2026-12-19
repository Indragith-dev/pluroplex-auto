"""Turn ranked candidates into PLUROPLEX posts and stories with one Gemini call (free tier, no billing).

The model also scores relevance 1-10 for our audience; anything under config.min_relevance is dropped.
Without GEMINI_API_KEY a plain fallback is used so the pipeline can still be previewed.
"""
import datetime as dt, json, os, re, time, requests

PROMPT = """You are the editor of PLUROPLEX, an Instagram pop-culture and youth media page (like a Kerala/India-first COMPLEX).
Audience: 16-30 year olds in Kerala and India who follow Malayalam and Indian cinema, music, hip-hop, streetwear, sport and internet culture.
Voice: bold, confident, premium, short global English. No clickbait lies, no rumours stated as fact, no politics, no crime or tragedy.

Below are today's candidate stories (headline + source). Some headlines are in Malayalam: read them, but write everything in English. For EACH candidate decide:
- relevance 1-10 for this audience RIGHT NOW (10 = everyone in Kerala/India youth is talking about it).
  Score 1-3 for: business/finance, weather, politics, crime, accidents, local civic news, anything a 20-year-old would scroll past.
- Then write our own original post. Use ONLY facts stated in the headline (and its "facts" line when given);
  do not invent numbers, dates, quotes or names. If the headline does not name a person (e.g. "a Mumbai Indians legend retires"), do NOT guess who it is anywhere (headline, caption, hashtags, keywords, image_subjects): keep it unnamed and give it relevance 5 or less. A "Wikipedia" candidate is trending because people are searching it:
  frame it as "why everyone is talking about X" using only the facts line.

Return JSON: {"items": [ ... one object per candidate, same order ... ]} where each object is:
{"id": <candidate id>,
 "relevance": <int>,
 "tag": "<1-3 word label for the pill, e.g. MOLLYWOOD, IFFK 2026, BOX OFFICE, MARVEL, IPL, PREMIER LEAGUE. It must fit THIS story only: never name a franchise, studio or league the story is not about (Dune is SCI-FI, not Marvel)>",
 "headline": "<cover headline, max 9 words, punchy, no emoji>",
 "highlight": "<1-2 words from the headline to colour>",
 "topic": "<kerala_india (Kerala, Malayalam or other Indian cinema, music, celebrities, culture) | global (international pop culture) | sports (any sport, including Indian cricket)>",
 "subject_kind":"<person | place | thing: what the photo should show>",
 "image_subjects": ["<1-3 exact English Wikipedia article titles of the REAL people (or venue/place) at the centre of the story, most photogenic first. Use the exact article title including any disambiguation, e.g. 'Chris Evans (actor)', 'Robert Downey Jr.', 'Mohanlal'. For a film, use its lead actor or director, never the film itself (posters are copyrighted). For a match, the star player. For a company or app, its founder or a star linked to the story.>"],
 "inset_subjects": ["<0-2 short Wikimedia Commons search phrases for a SECOND real photo shown small in the corner, adding context to the main one: the character or role they are famous for as a costume/cosplay/exhibit photo (e.g. 'Iron Man suit exhibit', 'Iron Man cosplay'), the co-star or rival in the story (exact article title, e.g. 'Zendaya'), or the stadium/venue. Must be different from image_subjects. Never a film poster, still or logo. Empty list if nothing fits.>"],
 "slide_title": "<title of the info slide, max 6 words>",
 "bullets": ["<2-4 short factual points restating the headline facts in our words>"],
 "story_headline": "<max 7 words for the 9:16 story version>",
 "keywords": ["<3-5 phrases people actually type into Instagram search for this story, most searched first, e.g. 'Avengers Doomsday', 'Chris Evans', 'Malayalam movies', 'IFFK 2026'>"],
 "caption": "<FIRST line: a hook that naturally contains the top keyword (Instagram search reads the caption). Then 1-3 short lines in our voice using the other keywords naturally, then a question to drive comments, then 'Source: <source>'. Put each of these on its own line (use \n), with a blank line before the question. No hashtags here. Max 600 chars>",
 "hashtags": ["<exactly 3-5 specific hashtags without # (Instagram allows at most 5): the story's subject, the scene, our niche. No generic ones like 'love' or 'instagood'>"],
 "alt_text": "<one plain sentence describing the photo and the story for screen readers and search, using the top keyword, max 200 chars>"}

Candidates:
"""


def _fallback(c):
    t = re.sub(r'\s+[-|]\s+[^-|]+$', '', c['title']).strip()
    return {'id': c['id'], 'relevance': 7, 'tag': c['topic'].split('_')[0].upper(), 'headline': ' '.join(t.split()[:9]),
            'highlight': '', 'image_subjects': [], 'slide_title': 'The story', 'bullets': [t],
            'story_headline': ' '.join(t.split()[:7]),
            'caption': f"{t}\n\nWhat do you think?\n\nSource: {c['source']}", 'hashtags': ['pluroplex', 'popculture'],
            'keywords': [], 'alt_text': t[:200], 'subject_kind': 'person', 'inset_subjects': []}


def write(cands, cfg):
    for i, c in enumerate(cands): c['id'] = i
    key = os.environ.get('GEMINI_API_KEY')
    if not key:
        print('GEMINI_API_KEY not set: using the plain fallback writer (preview only)')
        return [_fallback(c) for c in cands]
    models = cfg.get('gemini_models') or [cfg['gemini_model']]
    out, size = [], int(cfg.get('gemini_batch', 6))
    for i in range(0, len(cands), size):   # small batches: one huge call can run past the timeout
        if i: time.sleep(int(cfg.get('gemini_pause', 8)))   # stay under the free per-minute limit
        for m in models:   # first model busy or rate-limited -> try the next free model
            got = _call(cands[i:i + size], f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", key)
            if got is not None:
                out += got; break
    if not out:
        raise SystemExit('Gemini wrote nothing for this slot (all batches failed)')
    return out


def _call(batch, url, key):
    """Returns the items, or None if this model could not answer (so the caller tries the next model)."""
    lines = '\n'.join(f"{c['id']}. [{c['topic']}] {c['title']}  (source: {c['source']}"
                      f"{', also ' + ', '.join(c['other_sources']) if c.get('other_sources') else ''})"
                      f"{chr(10) + '   facts: ' + c['facts'] if c.get('facts') else ''}" for c in batch)
    today = (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).strftime('%d %B %Y')
    when = (f"Today is {today}. Background facts may be old: never call something upcoming, 'arriving' or "
            "'set for' a date that has already passed; if a film is already out, say so (in cinemas now, opening weekend)." + chr(10))
    body = {'contents': [{'parts': [{'text': PROMPT + when + lines}]}],
            'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.7}}
    r = None
    for attempt in range(3):   # free tier is sometimes slow (timeout), overloaded (503) or rate-limited (429)
        try:
            r = requests.post(url, params={'key': key}, json=body, timeout=120)
            if r.status_code not in (429, 500, 503): break
            print(f'Gemini busy ({r.status_code}), retrying')
        except requests.exceptions.RequestException as e:
            print(f'Gemini timeout/network error ({type(e).__name__}), retrying')
        if attempt < 2: time.sleep(20 * (attempt + 1))
    if r is None or r.status_code != 200:
        print(f"{url.split('/models/')[1].split(':')[0]} failed for this batch ({r.status_code if r is not None else 'no response'})")
        return None
    try:
        items = json.loads(r.json()['candidates'][0]['content']['parts'][0]['text'])['items']
    except (KeyError, IndexError, ValueError) as e:
        print(f'Gemini returned unreadable JSON ({e}); trying the next model')
        return None
    ids = {c['id'] for c in batch}
    return [it for it in items if it.get('id') in ids]
