# YouTube Transcript Fetcher (GitHub Action)

Save YouTube transcripts and subtitles as files inside your GitHub workflow. Text, JSON and SRT.

Hi, I'm Finn. I built this with my brother. The Action runs our hosted [YouTube Transcript Scraper](https://apify.com/codespace/youtube-transcript-scraper?utm_source=github&utm_medium=readme&utm_campaign=youtube-transcript-action&utm_content=top) on Apify, so **the links and costs below are for our own product**. The Action itself is free and MIT licensed.

![How it works: add the step, the workflow runs, files appear](docs/how-it-works.gif)

## Quick start

1. Make a free Apify account and copy your token: https://console.apify.com/settings/integrations
2. In your repo: **Settings → Secrets and variables → Actions → New repository secret**, name it `APIFY_TOKEN`.
3. Add this workflow, `.github/workflows/transcripts.yml`:

```yaml
name: Fetch transcripts
on:
  workflow_dispatch:
  schedule:
    - cron: '0 6 * * 1'   # every Monday

jobs:
  transcripts:
    runs-on: ubuntu-latest
    permissions:
      contents: write
    steps:
      - uses: actions/checkout@v4
      - uses: Codespaceapi/youtube-transcript-action@v1
        with:
          apify-token: ${{ secrets.APIFY_TOKEN }}
          urls: |
            https://www.youtube.com/@TED
          max-videos-per-source: 5
          formats: txt,json
          max-cost-usd: 1
      - name: Commit the files
        run: |
          git config user.name "github-actions"
          git config user.email "github-actions@users.noreply.github.com"
          git add transcripts
          git diff --cached --quiet || git commit -m "Update transcripts"
          git push
```

## Inputs

| Input | Default | What it does |
|---|---|---|
| `apify-token` | required | Your Apify token. Use a secret. |
| `urls` | required | Video, Shorts, channel or playlist links. One per line or comma-separated. |
| `languages` | `en` | Preferred caption languages. First match wins. |
| `max-videos-per-source` | `10` | For channels and playlists: how many videos per link. |
| `output-dir` | `transcripts` | Folder for the files. |
| `formats` | `txt,json` | Any of `txt`, `json`, `srt`. |
| `max-cost-usd` | `1` | Spending limit for the run. The run stops before it goes over. |
| `fail-on-empty` | `false` | Fail the step if no transcript was saved. |

## Outputs

`saved` (number of transcripts), `skipped` (videos without a transcript), `output-dir`.

## What does it cost?

The Action is free. The Actor charges per transcript: about **$0.0025 each on the Apify Starter plan** (1,000 transcripts is about $2.50). Videos without captions, private or blocked videos are free. Prices can change; check the [Actor page](https://apify.com/codespace/youtube-transcript-scraper?utm_source=github&utm_medium=readme&utm_campaign=youtube-transcript-action&utm_content=cost). The free Apify plan includes monthly credit, which is enough to try this.

## Good to know

- Files are named `<videoId>.txt/.json/.srt`. A `.txt` file starts with the title and link.
- A video can have no transcript (`no_captions`, private, age restricted). You get a workflow warning, not an error, unless you set `fail-on-empty: true`.
- Your token is sent only to `api.apify.com`, in a header. It is masked in logs.
- Only Python 3 from the runner is used. No packages are installed.
- Always use a spending limit in scheduled workflows.

## More

- Python and Node examples for the same Actors: [youtube-scraper-examples](https://github.com/Codespaceapi/youtube-scraper-examples)
- Agent skills for Claude and others: [youtube-data-skills](https://github.com/Codespaceapi/youtube-data-skills)

Respect copyright and YouTube's terms. You are responsible for how you use transcripts.
