#!/usr/bin/env python3
"""Save my Discogs record collection to _data/discogs.json for the site.

Discogs' API no longer answers without a login, so the page can't load the collection from the browser;
this runs daily in .github/workflows/hobby-data.yml instead. Needs DISCOGS_TOKEN, a personal access token
from https://www.discogs.com/settings/developers. Run locally with:  DISCOGS_TOKEN=... python3 bin/discogs_fetch.py
"""
import datetime
import json
import os
import re
import time
import urllib.parse
import urllib.request

USERNAME = "manye31"
OUT = os.path.join(os.path.dirname(__file__), "..", "_data", "discogs.json")


def get(path, token):
    request = urllib.request.Request(
        "https://api.discogs.com" + path,
        headers={"Authorization": "Discogs token=" + token, "User-Agent": "manye31.github.io hobby page"},
    )
    with urllib.request.urlopen(request) as response:
        return json.load(response)


def clean_name(name):
    """'Artist (2)' is Discogs' way of telling same-named artists apart; hide that suffix."""
    return re.sub(r"\s\(\d+\)$", "", name)


def artist_line(artists):
    line = ""
    for i, artist in enumerate(artists):
        line += clean_name(artist.get("anv") or artist["name"])
        if i < len(artists) - 1:
            join = artist.get("join") or ","
            line += ", " if join == "," else f" {join} "
    return line


def format_line(formats):
    parts = []
    for f in formats:
        qty = int(f.get("qty") or 1)
        bits = [f"{qty}×" if qty > 1 else "", f.get("name", ""), ", ".join(f.get("descriptions") or [])]
        parts.append(" ".join(b for b in bits if b))
    return " + ".join(parts)


def to_record(release):
    info = release["basic_information"]
    labels = info.get("labels") or []
    return {
        "id": info["id"],
        "title": info["title"],
        "artist": artist_line(info.get("artists") or []),
        "year": info.get("year") or None,
        "cover": info.get("cover_image") or None,
        "thumb": info.get("thumb") or None,
        "added": release["date_added"],
        "genres": info.get("genres") or [],
        "styles": info.get("styles") or [],
        "label": clean_name(labels[0]["name"]) if labels else "",
        "format": format_line(info.get("formats") or []),
    }


def main():
    token = os.environ["DISCOGS_TOKEN"]
    records = []
    page = 1
    while True:
        data = get(
            f"/users/{urllib.parse.quote(USERNAME)}/collection/folders/0/releases"
            f"?per_page=100&sort=added&sort_order=desc&page={page}",
            token,
        )
        records += [to_record(r) for r in data["releases"]]
        if page >= data["pagination"]["pages"]:
            break
        page += 1
        time.sleep(1)  # stay well under Discogs' 60 requests a minute

    out = {"username": USERNAME, "updated": datetime.date.today().isoformat(), "records": records}

    # Only rewrite the file when the collection changed, so the daily job doesn't commit just to bump the date
    try:
        with open(OUT) as f:
            if json.load(f).get("records") == records:
                print("No changes")
                return
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    with open(OUT, "w") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Wrote {len(records)} records to {OUT}")


if __name__ == "__main__":
    main()
