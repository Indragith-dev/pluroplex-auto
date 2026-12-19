"""Prepare one review slot: gather trends, rank, write, render cards, and write queue/<date>/<HHMM>/manifest.json.

usage: python src/plan.py [--slot 12:00] [--date 2026-12-18]
"""
import argparse, datetime as dt, glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gather, images, reel, render, writer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ist_now(cfg):
    return dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=cfg['timezone_offset_minutes'])


def load_history(days=3):
    """Titles and topics of everything already queued in the last few days (dedupe + daily mix)."""
    out = []
    for m in glob.glob(os.path.join(ROOT, 'queue', '*', '*', 'manifest.json')):
        try:
            d = dt.date.fromisoformat(m.replace('\\', '/').split('/')[-3])
        except ValueError:
            continue
        if (dt.date.today() - d).days <= days:
            for it in json.load(open(m, encoding='utf-8'))['items']:
                out.append({**it, 'date': d.isoformat()})
    return out


def want_for_slot(cfg, kind, made_today, n):
    """Spread the 70/20/10 mix across the day: give this slot to the topics furthest behind their daily target."""
    per_day = min(cfg['per_slot'][kind] * len(cfg['slots_ist']),
                  cfg['max_posts_per_day' if kind == 'posts' else 'max_stories_per_day'])
    target = {t: per_day * s for t, s in cfg['mix'].items()}
    have = {t: sum(1 for h in made_today if h['kind'] == kind[:-1] and h['topic'] == t) for t in cfg['mix']}
    want = {t: 0 for t in cfg['mix']}
    for _ in range(n):
        t = max(cfg['mix'], key=lambda t: target[t] - have[t] - want[t])
        want[t] += 1
    return want


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--slot'); ap.add_argument('--date'); ap.add_argument('--out', default=os.path.join(ROOT, 'queue'))
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))
    now = ist_now(cfg)
    date = a.date or now.date().isoformat()
    slot = a.slot or min(cfg['slots_ist'], key=lambda s: abs((dt.datetime.combine(now.date(), dt.time.fromisoformat(s))
                                                                - now.replace(tzinfo=None)).total_seconds()))
    slot_dir = os.path.join(a.out, date, slot.replace(':', ''))
    brand = render.Brand(cfg)

    hist = load_history()
    made_today = [h for h in hist if h['date'] == date]
    n_posts = cfg['per_slot']['posts']; n_stories = cfg['per_slot']['stories']
    want_p = want_for_slot(cfg, 'posts', made_today, n_posts)
    want_s = want_for_slot(cfg, 'stories', made_today, n_stories)
    print('slot', date, slot, '| posts', want_p, '| stories', want_s)

    cands, signal = gather.collect(cfg)
    ranked = gather.rank(cands, signal, cfg, [h['title'] for h in hist])
    print(f'{len(cands)} candidates -> {len(ranked)} ranked stories')
    want_total = {t: want_p[t] + want_s[t] for t in cfg['mix']}
    pool = []
    for t, k in want_total.items():
        pool += [r for r in ranked if r['topic'] == t][:k + int(cfg.get('spares', 3))]   # spares: the editor rejects some, some have no photo
    if not pool:
        sys.exit('Nothing to post: no ranked stories.')

    written = {w['id']: w for w in writer.write(pool, cfg)}
    for c in pool:   # the editor read the story, so its topic beats keyword matching (e.g. Malayalam cricket headlines)
        if written.get(c['id'], {}).get('topic') in cfg['mix']: c['topic'] = written[c['id']]['topic']
    good = [(c, written[c['id']]) for c in pool if c['id'] in written
            and written[c['id']].get('relevance', 0) >= cfg['min_relevance']]
    good.sort(key=lambda cw: -(cw[1]['relevance'] * 2 + cw[0]['score']))

    slot_start = dt.datetime.fromisoformat(f'{date}T{slot}') - dt.timedelta(minutes=cfg['timezone_offset_minutes'])
    items, used, used_photos, photos, no_photo, insets = [], set(), set(), {}, [], {}

    def has_photo(c, w):
        """A story only goes out with a real photo; otherwise it is dropped and the next one is tried."""
        if c['id'] not in photos:
            def clear_face(hit):   # people stories need the person clearly in frame, not a crowd or a wide stage shot
                img = render.load_photo(hit['data'])
                return bool(img) and render.person_photo_ok(img)
            p = images.find(w.get('image_subjects') or [], w['headline'], used_photos,
                            ok=None if w.get('subject_kind') == 'place' else clear_face)
            pic = render.load_photo(p['data']) if p else None
            photos[c['id']] = (p, pic) if pic else None
            if pic:
                used_photos.add(p['page'])
                ins = w.get('inset_subjects') or []
                q = images.find(ins, '', used_photos | {p['page']}) if ins else None
                ipic = render.load_photo(q['data']) if q else None
                if ipic:
                    insets[c['id']] = (q, ipic); used_photos.add(q['page'])
            else: no_photo.append(f"{w['headline']} (tried {w.get('image_subjects')})")
        return photos[c['id']] is not None

    def take(kind, want):
        chosen = []
        for t, k in want.items():
            for c, w in good:
                if len([x for x in chosen if x[0]['topic'] == t]) >= k: break
                if c['id'] in used or c['topic'] != t or not has_photo(c, w): continue
                used.add(c['id']); chosen.append((c, w))
        # fill any gap from other topics; if there still aren't enough with photos, post fewer
        for c, w in good:
            if len(chosen) >= sum(want.values()): break
            if c['id'] not in used and has_photo(c, w): used.add(c['id']); chosen.append((c, w))
        return chosen

    posts, stories = take('posts', want_p), take('stories', want_s)
    for cw in posts:   # short on stories? a story version of this slot's posts (same photo, 9:16) fills the gap
        if len(stories) >= sum(want_s.values()): break
        if cw not in stories: stories.append(cw)
    if no_photo: print('dropped (no usable photo):', '; '.join(no_photo))
    reels = stories[:int(cfg['per_slot'].get('reels', 1))]   # the top story also goes out as a short Reel
    spread = cfg['spread_minutes']

    def full_caption(w, credit):
        tags = ' '.join('#' + h.lstrip('#').replace(' ', '') for h in w.get('hashtags', [])[:5])   # Instagram caps posts at 5
        cap = w['caption'].strip()
        kw = [k for k in w.get('keywords', []) if k and k.lower() not in cap.lower()]
        if kw: cap += '\n\n' + ' · '.join(kw[:3])   # search keywords the caption didn't already use
        out = f"{cap}\n\n{tags}"
        return out + f"\n\n{credit}" if credit else out

    for _, w in posts + stories:
        w['tag'] = re.sub(r'^MOL+Y*W+O+D(?= |$)', 'MOLLYWOOD', (w.get('tag') or '').upper())
    for kind, group in (('post', posts), ('story', stories), ('reel', reels)):
        for i, (c, w) in enumerate(group):
            offset = int(spread * i / max(1, len(group))) + {'post': 0, 'story': 20, 'reel': 45}[kind]
            when = slot_start + dt.timedelta(minutes=offset)
            photo, pic = photos[c['id']]
            iphoto, ipic = insets.get(c['id'], (None, None))
            credit = photo['credit'] + (f"; inset: {iphoto['credit'].replace('Photo: ', '')}" if iphoto and iphoto.get('credit') else '')
            src_line = f"Source: {c['source']}"
            stem = f"{kind}{i + 1}"
            files = []
            if kind == 'post':
                cov = render.cover(brand, w['headline'], w['tag'], w.get('highlight', ''), pic,
                                   credit or src_line, render.POST, keyword=w['tag'], inset=ipic)
                files.append(render.save_jpeg(cov, os.path.join(slot_dir, f'{stem}_1.jpg')))
                if w.get('bullets'):
                    files.append(render.save_jpeg(render.text_slide(brand, w.get('slide_title', ''), w['bullets'], 2, 3),
                                                  os.path.join(slot_dir, f'{stem}_2.jpg')))
                files.append(render.save_jpeg(render.end_slide(brand), os.path.join(slot_dir, f'{stem}_end.jpg')))
                caption = full_caption(w, credit)
            elif kind == 'reel':
                card = os.path.join(slot_dir, f'{stem}_card.jpg')
                render.save_jpeg(render.cover(brand, w.get('story_headline') or w['headline'], w['tag'], w.get('highlight', ''),
                                              pic, credit or src_line, render.STORY, keyword=w['tag'], inset=ipic), card)
                files.append(reel.make_reel(card, os.path.join(slot_dir, f'{stem}.mp4')))
                os.remove(card)
                caption = full_caption(w, credit)
            else:
                st = render.cover(brand, w.get('story_headline') or w['headline'], w['tag'], w.get('highlight', ''),
                                  pic, credit or src_line, render.STORY, keyword=w['tag'], inset=ipic)
                files.append(render.save_jpeg(st, os.path.join(slot_dir, f'{stem}.jpg')))
                caption = ''
            items.append({'kind': kind, 'topic': c['topic'], 'title': c['title'], 'source': c['source'],
                          'source_url': c['url'], 'relevance': w['relevance'], 'score': c['score'],
                          'headline': w['headline'], 'caption': caption, 'keywords': w.get('keywords', []),
                          'tag': w['tag'], 'photo_page': photo.get('page', ''), 'inset_page': iphoto.get('page', '') if iphoto else '',
                          'alt_text': (w.get('alt_text') or w['headline'])[:500] if kind == 'post' else '',
                          'files': [os.path.relpath(f, ROOT).replace('\\', '/') for f in files],
                          'scheduled_utc': when.strftime('%Y-%m-%dT%H:%M:%SZ'), 'status': 'queued'})

    if not items:
        print('No story had a usable real photo: nothing queued for this slot.'); return
    os.makedirs(slot_dir, exist_ok=True)
    man = {'date': date, 'slot': slot, 'created_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
           'items': items}
    json.dump(man, open(os.path.join(slot_dir, 'manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    write_review(man, slot_dir)
    print(f'queued {len(posts)} posts + {len(stories)} stories + {len(reels)} reels in {os.path.relpath(slot_dir, ROOT)}')


def write_review(man, slot_dir):
    """Markdown for the pull request: what will go out, when, why it was picked."""
    repo = os.environ.get('GITHUB_REPOSITORY'); branch = os.environ.get('REVIEW_BRANCH', 'main')
    base = f'https://raw.githubusercontent.com/{repo}/{branch}/' if repo else '../../../'
    off = dt.timedelta(minutes=330)
    lines = [f"## PLUROPLEX slot {man['date']} {man['slot']} IST",
             'Merge this PR to approve. Delete a card\'s files and its entry in manifest.json to drop it.', '']
    for it in man['items']:
        t = (dt.datetime.fromisoformat(it['scheduled_utc'].replace('Z', '+00:00')) + off).strftime('%H:%M')
        lines.append(f"### {it['kind'].upper()} at {t} IST · {it['topic']} · relevance {it['relevance']}/10")
        lines.append(f"**{it['headline']}**  \nFrom: [{it['source']}]({it['source_url']})")
        lines.append(' '.join(f"[Watch the Reel (8 s video)]({base}{f})" if f.endswith('.mp4')
                              else f"<img src=\"{base}{f}\" width=\"180\">" for f in it['files']))
        if it.get('keywords'):
            lines.append('Search keywords: ' + ', '.join(it['keywords']))
        if it.get('alt_text'):
            lines.append('Alt text: ' + it['alt_text'])
        if it['caption']:
            lines.append('```\n' + it['caption'] + '\n```')
        lines.append('')
    open(os.path.join(slot_dir, 'REVIEW.md'), 'w', encoding='utf-8').write('\n'.join(lines))


if __name__ == '__main__':
    main()
