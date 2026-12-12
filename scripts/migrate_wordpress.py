"""One-time import of the WordPress articles from ask-lepius.com into _posts/ (shown on the site as Insights).

Run by the "Import WordPress articles" GitHub Action (Actions tab > Run workflow).
Downloads every post and its images, converts them to Markdown, and keeps the
original web addresses (e.g. /trust-must-be-two-way/) so old links keep working.
"""
import html, json, os, re, sys, urllib.parse, urllib.request
from markdownify import markdownify as md

SITE = "https://ask-lepius.com"
UA = {"User-Agent": "Mozilla/5.0 (site migration)"}
IMG_DIR = "assets/img/posts"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def save_image(url):
    url = html.unescape(url)
    name = os.path.basename(urllib.parse.urlparse(url).path)
    if not name:
        return url
    os.makedirs(IMG_DIR, exist_ok=True)
    path = os.path.join(IMG_DIR, name)
    if not os.path.exists(path):
        try:
            open(path, "wb").write(get(url))
        except Exception as e:  # keep going if one image is missing
            print("image failed:", url, e, file=sys.stderr)
            return url
    return "/" + path


def main():
    posts = json.loads(get(f"{SITE}/wp-json/wp/v2/posts?per_page=100&_embed=wp:featuredmedia"))
    os.makedirs("_posts", exist_ok=True)
    for p in posts:
        body = p["content"]["rendered"]
        # pull lazy-load real sources, then localise all ask-lepius images
        body = re.sub(r'<img[^>]*?data-(?:lazy-)?src="([^"]+)"[^>]*>', r'<img src="\1">', body)
        body = re.sub(r'(https?://(?:www\.)?ask-lepius\.com/wp-content/uploads/[^"\'\s)]+)',
                      lambda m: save_image(m.group(1)), body)
        body = re.sub(r'https?://(?:www\.)?ask-lepius\.com/', "/", body)
        text = md(body, heading_style="ATX", bullets="-").strip()
        text = re.sub(r"\n{3,}", "\n\n", text)
        title = html.unescape(re.sub("<[^>]+>", "", p["title"]["rendered"])).strip()
        excerpt = html.unescape(re.sub("<[^>]+>", "", p["excerpt"]["rendered"])).strip()
        excerpt = re.sub(r"\s*(\[…\]|\[&hellip;\]|…)\s*$", "…", excerpt)
        image = ""
        media = p.get("_embedded", {}).get("wp:featuredmedia") or []
        if media and media[0].get("source_url"):
            image = save_image(media[0]["source_url"])
        date = p["date"][:10]
        fm = {
            "title": title,
            "date": p["date"].replace("T", " "),
            "permalink": f"/{p['slug']}/",
            "excerpt": excerpt[:300],
        }
        if image:
            fm["image"] = image
        front = "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in fm.items())
        fname = f"_posts/{date}-{p['slug'].strip('_-')[:60] or p['id']}.md"
        open(fname, "w", encoding="utf-8").write(f"---\n{front}\n---\n\n{text}\n")
        print("wrote", fname)


if __name__ == "__main__":
    main()
