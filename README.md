# RichLogic Automation

Automated viral content scouting system for your finance & motivation TikTok niche.

This system watches accounts like `@filmxhistory`, `@zackdfilms92`, and `@dr_jj10022`, finds posts that cross 100k views and 10k likes, downloads them, and produces a trends report so you always know what's blowing up.

---

## What's included

| File | What it does |
|---|---|
| `scout.py` | Searches TikTok by keyword and scans target accounts for viral posts |
| `downloader.py` | Downloads the viral videos to your `downloads/` folder |
| `analyzer.py` | Reads the metadata and produces a trends report (hashtags, sounds, best days) |
| `monitor.py` | Watches competitor accounts for brand-new posts and alerts when they go viral |
| `run.py` | The main launcher — runs everything in order or on a schedule |
| `setup.bat` | One-click Windows setup script |

---

## Step 1 — Run setup

Double-click `setup.bat` or run it from Command Prompt:

```
setup.bat
```

This will:
- Check that Python is installed
- Create a virtual environment
- Install all required packages
- Create your `.env` file from the template
- Create the `data/` and `downloads/` folders

> **If you don't have Python:** Download it from [python.org](https://www.python.org/downloads/) and make sure you check **"Add Python to PATH"** during installation.

---

## Step 2 — Configure your .env file

Open the `.env` file (it's in the same folder as `setup.bat`) with Notepad.

You'll see placeholders like `your_youtube_api_key_here`. Replace each one with your real key:

```
YOUTUBE_API_KEY=AIzaSyABCD...
INSTAGRAM_APP_ID=1234567890
INSTAGRAM_APP_SECRET=abc123def456...
INSTAGRAM_ACCESS_TOKEN=EAABwzLixnjYBO...
TIKTOK_CLIENT_KEY=aw1234...
TIKTOK_CLIENT_SECRET=xyz789...
TARGET_ACCOUNTS=filmxhistory,zackdfilms92,dr_jj10022
NICHE_KEYWORDS=financial quotes,ways to make money,success stories,motivation,wealth,mindset
MIN_VIEWS=100000
MIN_LIKES=10000
```

You can leave `TARGET_ACCOUNTS` and `NICHE_KEYWORDS` as-is or customize them.

> **Note:** The system works without API keys for basic TikTok scouting — it uses `yt-dlp` to scrape public data. API keys unlock additional platform integrations.

---

## Step 3 — Activate the virtual environment

Every time you open a new Command Prompt window, activate the environment first:

```
venv\Scripts\activate
```

You'll see `(venv)` appear at the start of your prompt — that means it's active.

---

## Step 4 — Run the system

### Run the full pipeline (recommended)

```
python run.py
```

This runs all four agents in order: Scout → Download → Analyze → Monitor.

### Run individual agents

| Command | What it does |
|---|---|
| `python run.py --scout` | Find new viral posts and save to `data/viral_posts.json` |
| `python run.py --download` | Download all posts in `data/viral_posts.json` to `downloads/` |
| `python run.py --analyze` | Read the metadata and print a trends report |
| `python run.py --monitor` | Check competitor accounts for new and newly-viral posts |

### Run automatically every 6 hours

```
python run.py --schedule
```

To change the interval (e.g. every 3 hours):

```
python run.py --schedule --interval 3
```

Press `Ctrl+C` to stop the scheduler.

---

## Where to find the output

| Path | Contents |
|---|---|
| `data/viral_posts.json` | All scouted viral post metadata |
| `data/downloaded.json` | Download history (success/fail per video) |
| `data/trends_report.json` | Full trends analysis (hashtags, sounds, best days) |
| `data/monitor_state.json` | Competitor monitoring state and alert history |
| `downloads/` | The actual video files |

---

## Troubleshooting

**"Python is not installed or not in your PATH"**
- Re-install Python from [python.org](https://www.python.org/downloads/) and check "Add Python to PATH".

**"yt-dlp not found"**
- Make sure you ran `setup.bat` first and your virtual environment is active (`venv\Scripts\activate`).

**Videos not downloading / TikTok blocking requests**
- TikTok regularly updates its anti-scraping measures. Run `pip install -U yt-dlp` to update yt-dlp to the latest version.
- Try adding a short delay between requests. This is normal behavior — just re-run the downloader later.

**No videos found when scouting**
- TikTok's search API changes frequently. Try updating yt-dlp: `pip install -U yt-dlp`
- Check that your keywords in `.env` are spelled correctly.

**The scheduler stopped unexpectedly**
- Check the terminal for an error message. Usually this is a network issue. Just restart with `python run.py --schedule`.

---

## Updating yt-dlp

TikTok changes its site frequently, so keeping yt-dlp up to date is important:

```
venv\Scripts\activate
pip install -U yt-dlp
```

---

## Tips for the finance/motivation niche

- **Best posting times** found by the analyzer are based on when viral content was uploaded — post at those times to match your audience's active hours.
- **Top hashtags** from the report go in your own captions. Use a mix of high-volume and mid-volume tags.
- **Trending sounds** — go to TikTok, search the sound name, and use it in your own video.
- Re-run `--scout` and `--monitor` daily, and `--analyze` after each batch of downloads to keep your report fresh.
