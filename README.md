# PLUROPLEX auto-poster

Free, always-on Instagram posting for @pluroplex, running on GitHub Actions. No laptop and no paid services.

## How a day runs

| IST | What happens |
|---|---|
| 22:00 (night before) | **prepare** builds the **08:00** slot and sends you an approval request |
| 10:00 / 14:00 / 18:00 | the same for the **12:00 / 16:00 / 20:00** slots (2 hours ahead) |
| On your phone | An ntfy alert shows the first cover. Tap it to open the review PR in the GitHub app. **Merge = approve.** To drop a card, delete its entry in `manifest.json` before merging. Close the PR to skip the whole slot. |
| every 20 min | **publish** posts only **approved** (merged) items once their time comes, at most 2 per run. Items more than 6 h late are skipped. Unapproved slots are closed and nothing from them is posted. |
| Mondays | **refresh-token** renews the 60-day Instagram token |

Stories without a usable real photo are dropped, never posted with a text-only card. If a slot has fewer good stories with photos, it posts fewer.

Each slot is 3 feed carousels (cover → info slide → PLUROPLEX end slide), 3 stories and 1 Reel, so 12 + 12 + 4 a day
(28 publishes, well under Instagram's API limit). If a slot is short on stories, the story versions of its posts fill in.

**Sizes:** feed posts are 1080×1350 (4:5, the tallest feed size), stories and Reels are 1080×1920 (9:16).
The profile grid now shows posts cropped to 3:4, so text and the logo stay at least 64 px from the sides.

**Reels:** our own 8-second video of the top story's 9:16 card (slow push-in, silent track). No other page's video is used.
Instagram's licensed music can't be added through the API; add a sound in the app if you want one.
The mix is balanced across the day at 70 % India/Kerala, 20 % global and 10 % sport. You can change it in `config.json`.

## Relevance

1. **Signals:** Google Trends Kerala, India and US (trending searches) and yesterday's most-viewed Wikipedia articles (English and Malayalam).
2. **Candidates:** the news linked to each Google trend (Kerala trends bring Malayalam headlines from Kerala outlets), the most-read
   Malayalam Wikipedia pages that are films or people in entertainment or sport, top English Wikipedia pages, and GDELT news lists.
   Gemini reads Malayalam headlines, writes in English, and sets the topic (Kerala/India, global, sport).
3. **Ranking score:** freshness + how many outlets carry the story + overlap with trending searches + topic keywords + search traffic.
   Stories already queued in the last 3 days are dropped, and so are `skip_words` (gold rate, weather, crime, politics…).
4. **Editor pass:** Gemini scores each one 1–10 for a 16–30 Kerala/India pop-culture audience. Anything under `min_relevance` (7) is dropped.
5. You approve the slot.

## Content rules built in

- The text is written in our own words, from facts in the headline only, with the source credited in the caption.
- Photos only come from Wikimedia Commons with free licences (CC0, PD, CC BY, CC BY-SA), credited on the card and in the caption,
  or from official stills you drop in `press/`. People stories need one clear face (group and wide stage shots are rejected), and
  the crop is centred on that face. No photo means the story is dropped.
  It never takes photos or videos from other pages or agencies, because that's what gets pages copyright-struck.
- The PLUROPLEX logo is in the bottom-right of every card, and every carousel ends with the PLUROPLEX slide (stacked PLURO / PLEX cracked logo).
- Instagram search: the caption's first line carries the main keyword, up to 3 more search keywords are added, at most 5 specific hashtags
  (Instagram's cap since Dec 2025), and every feed post gets alt text.
- Gemini never guesses a name the headline doesn't give.

## One-time setup (accounts are yours to create)

1. **GitHub:** create a **public** repo (public = free Actions minutes and image links Instagram can fetch) and push this folder.
2. **Gemini:** create an API key at aistudio.google.com with billing off, then add the repo secret `GEMINI_API_KEY`.
3. **Instagram API:** at developers.facebook.com, create an app → add **Instagram** → *API setup with Instagram login*.
   Add @pluroplex as an Instagram tester and accept the invite in the app. Generate a token with
   `instagram_business_basic` + `instagram_business_content_publish`. Add the repo secrets `IG_USER_ID` and `IG_ACCESS_TOKEN`.
4. **Token refresh:** create a fine-grained PAT (this repo only, *Secrets: read and write*) and save it as the secret `GH_PAT`.
5. **Phone alerts:** install the ntfy app, subscribe to a long random topic name (e.g. `pluroplex-7f3k9q2x`), and save it as the secret `NTFY_TOPIC`.
6. Run **Prepare slot** once with *Run workflow* to test it.

## Local preview

```
python src/plan.py --slot 20:00 --out queue/_test      # without GEMINI_API_KEY it uses a plain fallback writer
python src/publish.py --dry-run
```
