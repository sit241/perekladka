#!/usr/bin/env python3
"""Read public GitHub release counts for .deb files. No authentication required."""
import json
from urllib.request import urlopen


def main():
    page = 1
    total = 0
    while True:
        url = f"https://api.github.com/repos/sit241/perekladka/releases?per_page=100&page={page}"
        with urlopen(url, timeout=15) as response:
            releases = json.load(response)
        for release in releases:
            for asset in release["assets"]:
                if asset["name"].endswith(".deb"):
                    count = asset["download_count"]
                    print(release["tag_name"], asset["name"], count)
                    total += count
        if len(releases) < 100:
            break
        page += 1
    print("Total .deb downloads", total)


if __name__ == "__main__":
    main()
