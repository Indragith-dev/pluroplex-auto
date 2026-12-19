"""Publish approved queue items that are due, through the Instagram API with Instagram Login.

Started by GitHub Actions the moment you merge a slot PR (--follow: stays up, posts each item at its time,
picks up newer approvals, saves status to git after every post). A timer run every 20 minutes is the backup.
Only manifests on main are approved (merged PRs).
Images are served from the public repo via raw.githubusercontent.com, which is what Instagram fetches.
Env: IG_USER_ID, IG_ACCESS_TOKEN, GITHUB_REPOSITORY. --dry-run prints what would go out.
"""
import argparse, datetime as dt, glob, json, os, subprocess, sys, time
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def graph(cfg):
    return f"https://graph.instagram.com/{cfg['graph_version']}"


def call(method, url, **params):
    params['access_token'] = os.environ['IG_ACCESS_TOKEN']
    r = requests.request(method, url, data=params if method == 'POST' else None,
                         params=params if method == 'GET' else None, timeout=120)
    js = r.json() if r.content else {}
    if r.status_code >= 400 or 'error' in js:
        raise RuntimeError(f"{method} {url.split('/')[-1]} -> {r.status_code}: {json.dumps(js.get('error', js))[:400]}")
    return js


def wait_ready(base, cid, tries=20):
    for _ in range(tries):
        st = call('GET', f'{base}/{cid}', fields='status_code').get('status_code')
        if st == 'FINISHED': return
        if st in ('ERROR', 'EXPIRED'): raise RuntimeError(f'container {cid} {st}')
        time.sleep(5)
    raise RuntimeError(f'container {cid} not ready')


def publish_item(cfg, it, raw_base):
    base = graph(cfg); uid = os.environ['IG_USER_ID']
    urls = [raw_base + f for f in it['files']]
    alt = {'alt_text': it['alt_text']} if it.get('alt_text') else {}
    if it['kind'] == 'reel':   # our own 8 s video made from the story card; also shown on the feed grid
        cid = call('POST', f'{base}/{uid}/media', media_type='REELS', video_url=urls[0], caption=it['caption'],
                   share_to_feed='true')['id']
        wait_ready(base, cid, tries=60)   # video processing takes longer than images
        return call('POST', f'{base}/{uid}/media_publish', creation_id=cid)['id']
    if it['kind'] == 'story':
        cid = call('POST', f'{base}/{uid}/media', image_url=urls[0], media_type='STORIES')['id']
    elif len(urls) == 1:
        cid = call('POST', f'{base}/{uid}/media', image_url=urls[0], caption=it['caption'], **alt)['id']
    else:   # alt text on the cover image; Instagram search and screen readers use it
        kids = [call('POST', f'{base}/{uid}/media', image_url=u, is_carousel_item='true', **(alt if i == 0 else {}))['id']
                for i, u in enumerate(urls)]
        for k in kids: wait_ready(base, k)
        cid = call('POST', f'{base}/{uid}/media', media_type='CAROUSEL', children=','.join(kids), caption=it['caption'])['id']
    wait_ready(base, cid)
    return call('POST', f'{base}/{uid}/media_publish', creation_id=cid)['id']


def quota(cfg):
    try:
        js = call('GET', f"{graph(cfg)}/{os.environ['IG_USER_ID']}/content_publishing_limit", fields='quota_usage,config')
        d = js['data'][0]; return d.get('quota_usage', 0), d.get('config', {}).get('quota_total', 50)
    except Exception as e:
        sys.exit(f'Instagram connection failed (check IG_ACCESS_TOKEN and IG_USER_ID): {e}')


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True)


def sync_and_save(msg='Publish status'):
    """Commit status changes and push; pull new approvals (merged slots) either way. Retries brief network errors."""
    git('add', 'queue')
    if git('diff', '--cached', '--quiet').returncode: git('commit', '-m', msg)
    for i in range(5):
        if git('pull', '--rebase', '-q', 'origin', 'main').returncode == 0 and git('push', '-q', 'origin', 'HEAD:main').returncode == 0:
            return
        time.sleep(20)
    print('warning: could not sync with GitHub this round')


def next_due():
    """Earliest scheduled time of any approved item still queued, or None."""
    times = []
    for m in glob.glob(os.path.join(ROOT, 'queue', '*', '*', 'manifest.json')):
        if '_test' in m or '_preview' in m: continue
        for it in json.load(open(m, encoding='utf-8'))['items']:
            if it['status'] == 'queued':
                times.append(dt.datetime.fromisoformat(it['scheduled_utc'].replace('Z', '+00:00')))
    return min(times) if times else None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--max', type=int, default=2, help='items per run, keeps posts spaced out')
    ap.add_argument('--follow', type=float, default=0, help='stay up this many hours, posting each item when due')
    a = ap.parse_args()
    if not a.follow or a.dry_run or not (os.environ.get('IG_ACCESS_TOKEN') and os.environ.get('IG_USER_ID')):
        return run_once(a)   # not connected yet: run_once says so and exits without waiting around
    end = time.time() + a.follow * 3600
    while True:
        sync_and_save()
        run_once(a)
        sync_and_save()
        nd = next_due()
        if nd is None:
            print('nothing left in the queue: done'); return
        wait = (nd - dt.datetime.now(dt.timezone.utc)).total_seconds()
        if time.time() + max(wait, 0) > end:
            print(f'next item at {nd:%H:%M} UTC is past this run; the next run takes it'); return
        if wait > 0:
            print(f'next item at {nd:%H:%M} UTC, waiting {int(wait // 60)} min'); time.sleep(min(wait, 600) + 5)


def run_once(a):
    cfg = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))
    raw_base = f"https://raw.githubusercontent.com/{os.environ.get('GITHUB_REPOSITORY', 'OWNER/REPO')}/main/"
    now = dt.datetime.now(dt.timezone.utc)
    stale = dt.timedelta(hours=cfg['stale_after_hours'])
    done, changed = 0, []
    if not a.dry_run and not (os.environ.get('IG_ACCESS_TOKEN') and os.environ.get('IG_USER_ID')):
        print('Instagram is not connected yet (IG_ACCESS_TOKEN / IG_USER_ID secrets missing): nothing published.')
        return
    if not a.dry_run:
        used, total = quota(cfg)
        print(f'Instagram connected: {used}/{total} API posts used in the last 24 h')
        if used >= total - 2:
            sys.exit(f'Instagram publishing quota nearly used: {used}/{total}')
    for m in sorted(glob.glob(os.path.join(ROOT, 'queue', '*', '*', 'manifest.json'))):
        if '_test' in m or '_preview' in m: continue
        man = json.load(open(m, encoding='utf-8')); dirty = False
        for it in man['items']:
            if it['status'] != 'queued': continue
            due = dt.datetime.fromisoformat(it['scheduled_utc'].replace('Z', '+00:00'))
            if due > now: continue
            if now - due > stale:
                it['status'] = 'skipped_stale'; dirty = True; continue
            if done >= a.max: break
            print(f"{'[dry] ' if a.dry_run else ''}{it['kind']}: {it['headline']}")
            if a.dry_run:
                done += 1; continue
            try:
                it['media_id'] = publish_item(cfg, it, raw_base)
                it['status'] = 'published'
                it['published_utc'] = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            except Exception as e:
                it['status'] = 'error'; it['error'] = str(e)[:300]; print('  failed:', e)
            dirty = True; done += 1
        if dirty and not a.dry_run:
            json.dump(man, open(m, 'w', encoding='utf-8'), ensure_ascii=False, indent=2); changed.append(m)
    print(f'{done} item(s) handled; {len(changed)} manifest(s) updated')


if __name__ == '__main__':
    main()
