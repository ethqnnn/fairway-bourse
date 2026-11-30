"""Tells Bing, Yandex and other IndexNow engines that pages changed, so new
prices are picked up within hours instead of weeks. Bing's index also feeds
ChatGPT search and Copilot. Run after each deploy.
"""
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = json.loads((ROOT / "site.json").read_text())


def main():
    sitemap = (ROOT / "dist" / "sitemap.xml").read_text()
    urls = [u.split("</loc>")[0] for u in sitemap.split("<loc>")[1:]]
    host = SITE["url"].split("//", 1)[1]
    body = {"host": host, "key": SITE["indexnow_key"], "keyLocation": f"{SITE['url']}/{SITE['indexnow_key']}.txt", "urlList": urls}
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        print("IndexNow:", r.status, len(urls), "urls")


if __name__ == "__main__":
    main()
