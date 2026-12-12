"""Fetch YouTube transcripts through the hosted Apify Actor and save them as files.

Only the Python standard library is used. Reads its settings from INPUT_* environment
variables (set by action.yml), so you can also run it locally:

    INPUT_APIFY_TOKEN=... INPUT_URLS=https://youtu.be/8jPQjjsBbIc python fetch_transcripts.py

Nothing is sent anywhere except to api.apify.com. Your token goes in a header, never in the URL.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ACTOR = "codespace~youtube-transcript-scraper"
API = "https://api.apify.com/v2/acts/" + ACTOR + "/run-sync-get-dataset-items"
TIMEOUT_SECONDS = 600


def split_list(value: str) -> list[str]:
    """Split on newlines and commas, drop empty items."""
    return [item.strip() for item in re.split(r"[\n,]+", value or "") if item.strip()]


def build_input(env: dict) -> dict:
    urls = split_list(env.get("INPUT_URLS", ""))
    if not urls:
        raise ValueError("Input 'urls' is empty. Give at least one YouTube link.")
    formats = {f.lower() for f in split_list(env.get("INPUT_FORMATS", "txt,json"))}
    unknown = formats - {"txt", "json", "srt"}
    if unknown:
        raise ValueError(f"Unknown format(s): {', '.join(sorted(unknown))}. Use txt, json, srt.")
    run_input = {
        "urls": urls,
        "languages": split_list(env.get("INPUT_LANGUAGES", "en")) or ["en"],
        "maxVideosPerSource": int(env.get("INPUT_MAX_VIDEOS") or 10),
    }
    if "srt" in formats:
        run_input["includeSrt"] = True
    return run_input


def call_actor(token: str, run_input: dict, max_cost: str) -> list[dict]:
    request = urllib.request.Request(
        f"{API}?maxTotalChargeUsd={float(max_cost)}",
        data=json.dumps(run_input).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", "replace")[:300]
        if error.code in (401, 403):
            raise RuntimeError("Apify rejected the token (401/403). Check the secret.") from error
        if error.code == 402:
            raise RuntimeError("Apify says the account has no credit left (402).") from error
        raise RuntimeError(f"Apify returned HTTP {error.code}: {body}") from error


def safe_name(video_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", video_id or "unknown")


def save_rows(rows: list[dict], out_dir: Path, formats: set[str]) -> tuple[int, list[dict]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    saved, skipped = 0, []
    for row in rows:
        if row.get("status") != "ok":
            skipped.append(row)
            continue
        name = safe_name(row.get("videoId", ""))
        if "txt" in formats:
            title = row.get("title") or name
            (out_dir / f"{name}.txt").write_text(f"{title}\n{row.get('url', '')}\n\n{row.get('text', '')}\n", encoding="utf-8")
        if "json" in formats:
            (out_dir / f"{name}.json").write_text(json.dumps(row, indent=2, ensure_ascii=False), encoding="utf-8")
        if "srt" in formats and row.get("srt"):
            (out_dir / f"{name}.srt").write_text(row["srt"], encoding="utf-8")
        saved += 1
    return saved, skipped


def set_output(env: dict, name: str, value: str) -> None:
    path = env.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")


def main(env: dict | None = None) -> int:
    env = dict(os.environ if env is None else env)
    token = env.get("INPUT_APIFY_TOKEN", "").strip()
    if not token:
        print(
            "::error::apify-token is empty. Add your Apify token as a repository secret and pass it in.\n"
            "No account yet? A free one is enough to try: https://console.apify.com/sign-up?utm_source=github&utm_medium=action&utm_campaign=youtube-transcript-action&utm_content=no-token"
        )
        return 1
    try:
        run_input = build_input(env)
        formats = {f.lower() for f in split_list(env.get("INPUT_FORMATS", "txt,json"))}
        print(f"::add-mask::{token}")
        rows = call_actor(token, run_input, env.get("INPUT_MAX_COST") or "1")
    except (ValueError, RuntimeError) as error:
        print(f"::error::{error}")
        return 1

    out_dir = Path(env.get("GITHUB_WORKSPACE") or ".") / (env.get("INPUT_OUTPUT_DIR") or "transcripts")
    saved, skipped = save_rows(rows, out_dir, formats)
    for row in skipped[:20]:
        print(f"::warning::No transcript for {row.get('url') or row.get('input')}: {row.get('status') or row.get('error')} {row.get('note', '')}".strip())
    print(f"Saved {saved} transcript(s) to {out_dir}. {len(skipped)} without a transcript (those are free).")
    set_output(env, "saved", str(saved))
    set_output(env, "skipped", str(len(skipped)))
    set_output(env, "output-dir", str(out_dir))
    if saved == 0 and (env.get("INPUT_FAIL_ON_EMPTY") or "false").lower() == "true":
        print("::error::No transcript could be saved.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
