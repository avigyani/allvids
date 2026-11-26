# Deploy — Video Downloader (phone-only steps)

Everything below is done from a phone browser. No PC, no payment.

## What you need

- A GitHub account (free) — the code lives there.
- A Render account (free) — the server runs there.
- A Google AdSense account — **only later**, for ads. Do not add any ad code until you have a real AdSense publisher ID (`ca-pub-XXXXXXXXXXXXXXXX`).

## Step 1 — Put the code on GitHub

1. Go to **github.com** and sign in.
2. Tap **+** (top right) → **New repository**.
3. Name: `video-downloader`. Keep it **Public**. Tap **Create repository**.
4. On the empty repo page tap **Add file** → **Upload files**.
5. Upload all files from the `video-downloader` folder:
   `index.html`, `style.css`, `app.js`, `server.py`, `requirements.txt`,
   `Dockerfile`, `render.yaml`, `.gitignore`, `DEPLOY.md`.
   (Do NOT upload the `.venv` folder — it is your local test setup only.)
6. Tap **Commit changes**.

## Step 2 — Deploy on Render (free)

1. Go to **render.com** and sign up with your GitHub account (free).
2. Tap **New +** → **Web Service**.
3. Choose **Build and deploy from a Git repository** and pick the `video-downloader` repo.
4. Settings:
   - **Name:** `video-downloader`
   - **Runtime:** `Docker`
   - **Plan:** **Free**
   - Leave the rest as it is. Render reads `render.yaml`/`Dockerfile` automatically.
5. Tap **Create Web Service**. The first build takes about 5–10 minutes.
6. When it says **Live**, tap the URL at the top — it looks like
   `https://video-downloader-xxxx.onrender.com`. That is your website.
   The frontend and the backend run on the same address, so there is
   nothing else to connect.

## Step 3 — Test it

1. Open your site URL on your phone.
2. Paste a public video link (try a TikTok link first — it worked in testing. Vimeo needs a login and will fail; Instagram/Facebook/X are untested, try them after).
3. Tap **Get video** — the title and thumbnail should appear.
4. Pick **MP4** and tap **Download**. The file should download.
5. Try **MP3** too (audio only).

## Step 4 — AdSense (later, when you have an account)

1. Apply for AdSense at **adsense.google.com** with your site URL.
   Approval usually takes a few days and needs some real traffic.
2. When approved, copy your ad code from AdSense.
3. In `index.html` there are two marked AdSense slots (top and bottom).
   Replace each placeholder `<div class="ad-slot">…</div>` with your real
   ad code (it contains your `ca-pub-…` publisher ID).
4. Upload the changed `index.html` to the GitHub repo (same Upload files
   step). Render redeploys automatically in a few minutes.

## Things to know (free tier limits)

- **Sleep:** the Render free plan sleeps after ~15 minutes with no
  traffic. The first visit after sleep can take about 1 minute to wake
  up — that is normal, not broken.
- **Slow / failed downloads:** very long videos can time out on the free
  plan. Instagram and Facebook sometimes block the server (login wall or
  bot check) — the site then shows a clear error. This is a limit of the
  platforms, not a bug in the site.
- **YouTube (v2 fix):** the server now runs a PO token provider so
  YouTube's bot check can pass. If YouTube still fails on Render,
  YouTube is blocking Render's datacenter IP — wait and retry later;
  TikTok/X/Facebook are not affected. YouTube errors now show a plain
  message instead of raw technical text.
- **YouTube (v3 fix):** when the web player is blocked, the server
  falls back to YouTube's Android player, which is not blocked the
  same way. YouTube downloads then come at 360p/720p instead of
  1080p — that is the trade-off for the fallback working.
- **Formats:** MP4 and WEBM are video, MP3 is audio only, AVI is a
  converted video format. M3U8 (HLS) links are downloaded as segments
  and merged into one MP4.
- **Copyright:** only download videos you own or that are free to use.

## Updating the site later

Edit a file, upload it to the same GitHub repo, and Render redeploys
it automatically. No other step is needed.
