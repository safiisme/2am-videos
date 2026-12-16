# 2AM video agent — run instructions

Every run makes ONE new 3D animated video for the **2AM** LinkedIn company page and posts it.
2AM is Safi's web design studio: simple one-page websites for small businesses (Malta, Italy, Europe).
Contact shown in every video and caption: info.2amweb@gmail.com

## 0. Safety rules (never break these)
- **Never post twice.** Before posting, read `history.json`. If an entry already has today's date (Europe/Malta), stop and report "already posted today".
- **Never re-send a video_url after a post call returned anything other than a clear error.** If LinkedIn says the video is still processing, wait 2–3 minutes and call again **with the returned `video_urn` only**. Up to 5 tries. If it still is not published, stop and report; do not post again.
- Business names in videos are **made up**. Never use a real business, a real person, a brand, or a competitor's name.
- No prices, claims or promises about 2AM itself beyond "one-page websites for small businesses". Prices shown inside the video belong to the fictional shop only.
- No Shopify links, no other company links. 2AM does not direct to any other company.
- English only. Friendly, short, plain words. No hashtags other than 3–5 relevant ones at the end.
- If anything fails (render, upload, post), do NOT improvise another posting route. Report the error to Safi and stop.

## 1. Setup
```
bash setup.sh            # must print SETUP_OK
```

## 2. Write a new episode
Read `history.json` and the files in `episodes/`. Pick a business type **not used in the last 6 posts**, from:
barber (icon scissors), garage (wrench), bakery (cake), café (cup), florist (flower), pet shop (paw),
restaurant (fork), gym (dumbbell), dentist (tooth), beauty salon (sparkle), plumber (drop), tailor (shirt), locksmith (key).

Copy the shape of `episodes/001-garage-rain.json` into `episodes/NNN-<slug>.json` (NNN = next number). Change:
- `id` (same as file name), `business`, `hero.name` (made-up, ≤ 16 characters), `hero.balcony` (a dark colour)
- `shops`: 7 short made-up shop names (index 3 is replaced by the hero)
- `search`: the query a real customer would type at 2AM, a results title, 2 made-up rivals with ratings
- `site`: domain (heroname.mt), icon from the list, tagline ≤ 34 chars, `listTitle` (Prices / Menu / Services / Treatments), 3 items with € prices, 2 opening-hours rows, CTA ≤ 22 chars
- `notifs`: 3 notifications that fit the business (bookings, orders, enquiries)
- `format`: the storytelling style. **Every video must have a brand-new script** — never reuse lines, phrases or the
  story wording of earlier episodes (read ALL files in `episodes/`, including `000-posted-15dec.json`). Pick a format not used in the last 4 episodes:
  - `owner` — the shop owner tells it in first person ("I closed my bakery at six…")
  - `customer` — the customer tells it in first person ("It's 2AM and I need a vet…")
  - `question` — opens with a question to business owners ("Where do your customers go when you're closed?")
  - `twoshops` — compares two shops: one with a website, one without
  - `timeline` — clock times as beats ("1:58. 2:00. 2:03…")
  - `myth` — a common belief, then the truth ("'My customers find me on Facebook.' Do they, at 2AM?")
  - `website` — the website itself speaks ("I'm a website. I never close.")
  - `tourist` — a visitor new to Malta looking for this kind of shop
  - `letter` — a short note to the owner ("Dear bakery owner, while you slept…")
  - `numbers` — counts that happen in the story only (3 searches, 1 booking…). Never invent statistics or research.
- `lines`: exactly 7 voice lines that follow the 7 picture beats of the video, told in the chosen format:
  1 night street (≤ 8 words) · 2 everything closed / rain or quiet (≤ 9 words) · 3 a customer searches on their phone (≤ 13 words)
  · 4 one shop's sign lights up because it has a website (≤ 8 words) · 5 the website on the phone: what it shows (≤ 12 words)
  · 6 morning, bookings/orders arrive (≤ 9 words) · 7 a 2AM sign-off (≤ 7 words, must start with "2AM", different from the last 3 episodes).
  Write "2AM" in `text` and "Two A M" in `say`.
  `engine/check_script.py` runs automatically and refuses scripts that repeat earlier ones. If it fails, rewrite and try again.
- `angle`: one line saying what is new about this story (who, situation).
- `look`: vary it every time — `mirror` true/false, `rain` true/false (rain at most every 3rd post), `opening` one of crane/low/side,
  `sky` a deep night colour, `dawn` a warm colour, `seed` = the episode number.
- `caption`: the LinkedIn text, 60–120 words, written fresh in the same format as the script (no reused sentences from earlier captions): a hook line, the problem, the point (customers find and book the shop with a website),
  what 2AM builds, `📩 info.2amweb@gmail.com`, then 3–5 hashtags incl. #SmallBusiness #Malta #2AM.
- `title`: a short video title (≤ 60 chars).

Vary the angle across episodes: a tourist looking for a place, a parent at night, a last-minute gift, an emergency, a night-shift worker, someone new to Malta, etc.

## 3. Render and check
```
python3 engine/make.py episodes/NNN-slug.json --stills    # 7 stills in work/NNN-slug/
python3 engine/make.py episodes/NNN-slug.json             # → out/NNN-slug.mp4 (~4 min)
```
If it prints `LINE n TOO LONG`, shorten that line and run again.
Look at the stills (Read the jpgs): text must be readable and not cut off. Fix the episode file if not.
Check the final file is 31 s and between 75 KB and 500 MB.

## 4. Upload the video (public link)
GitHub releases are not available to the agent, so the video is committed to the repo:
```
cp out/NNN-slug.mp4 videos/NNN-slug.mp4
git add videos/NNN-slug.mp4 episodes/NNN-slug.json
git -c user.name=2AM-agent -c user.email=info.2amweb@gmail.com commit -m "Video NNN"
git -c push.negotiate=true push
```
Public URL: `https://raw.githubusercontent.com/safiisme/2am-videos/main/videos/NNN-slug.mp4`
Check it with `curl -sIL <url>`: it must return HTTP 200 and the right content-length before posting (wait 10 s and retry up to 3 times).
Keep the repo small: delete videos older than 6 weeks from `videos/` (they are already on LinkedIn).

## 5. Post
Re-check `history.json` for today's date (rule 0). Then call the Windsor.ai tool
`linkedin_organic_create_video_post` with `account` = `144244548`, `video_url` = the URL above, `title` = episode title, `commentary` = episode caption.
Follow rule 0 for "still processing".

## 6. Record and report
Add to `history.json` → `posted`: `{ "date": "YYYY-MM-DD", "id": "...", "business": "...", "angle": "...", "post": "<what the tool returned>" }`.
Commit history (`git add history.json && git commit -m "Post NNN" && git -c push.negotiate=true push`).
Send Safi a short message: what was posted, the caption's first line, and the video file.
