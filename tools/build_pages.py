#!/usr/bin/env python3
"""Build static, search-indexable pages from products.js.

The main store opens products with #hash links, which search engines treat as
one page. This script writes one real page per product (p/<id>.html), one per
collection (c/<cat>.html), a full design index (p/index.html) and a sitemap
listing all of them. Re-run it whenever products.js changes:

    python3 tools/build_pages.py
"""
import html
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://kratos0686.github.io/layerwright/"

CATS = {
    "gothic":   ("Gothic Collection", "Gothic 3D printing files: dark home decor, cathedral staircases, gargoyles, ravens and spires. Support-free STLs, instant download."),
    "mom":      ("For Mom", "3D printing files for Mom: hands-free helpers and organizers she'll use every day. Support-free STLs, instant download."),
    "dad":      ("For Dad", "3D printing files for Dad: shop and garage helpers, tool holders and jigs. Support-free STLs, instant download."),
    "kids":     ("For Kids", "3D printable toys for kids: print-in-place fidgets and STEM toys. Support-free STLs, instant download."),
    "holiday":  ("Holiday", "Holiday 3D printing files: Christmas ornaments, a menorah, gift boxes and decor. Support-free STLs, instant download."),
    "workshop": ("Pro Tools", "Jobsite 3D printing files for restoration and mitigation techs, including the ConduitWall dust barrier kit. Support-free STLs, instant download."),
}

e = html.escape


def load():
    src = (ROOT / "products.js").read_text(encoding="utf-8")
    prods = json.loads(re.search(r"window\.LW_PRODUCTS\s*=\s*(\[.*?\]);", src, re.S).group(1))
    store = json.loads(re.search(r"window\.LW_STORE\s*=\s*(\{.*?\});", src, re.S).group(1))
    return prods, store


def cents(price):
    return round(float(price.replace("$", "").replace(",", "")) * 100)


def clip(text, n=155):
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


CSS = """
:root{color-scheme:light dark;--bg:light-dark(#fff8ec,#140d06);--ink:light-dark(#1d1207,#fbefe0);
--mute:light-dark(#6a5440,#c9b093);--card:light-dark(#fff,#1f150b);--line:light-dark(#f0dcc0,#3b2a17);
--co:#ff7a00;--coText:light-dark(#a84300,#ffa64d);--onCo:#1d1207}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Manrope,system-ui,sans-serif}
h1,h2,h3{font-family:Unbounded,system-ui,sans-serif;line-height:1.1;margin:0 0 12px;text-wrap:balance}
h1{font-size:clamp(28px,4.5vw,44px)}h2{font-size:22px;margin-top:28px}h3{font-size:16px;font-weight:500}
a{color:inherit}.wrap{max-width:1100px;margin:0 auto;padding:16px max(4vw,16px) 48px}
header.top{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:14px max(4vw,16px);border-bottom:1px solid var(--line)}
header.top a{text-decoration:none;font-family:Unbounded,system-ui,sans-serif;font-weight:700}
.crumbs{font-size:14px;color:var(--mute);margin:8px 0 16px}.crumbs a{color:var(--coText)}
.prod{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:32px;align-items:start}
@media (max-width:760px){.prod{grid-template-columns:1fr}}
.prod img{width:100%;height:auto;border-radius:14px;border:1px solid var(--line);background:var(--card)}
.thumbs{display:grid;grid-template-columns:repeat(auto-fill,minmax(90px,1fr));gap:8px;margin-top:8px}
.price{font-size:28px;font-weight:700;margin:8px 0}.was{color:var(--mute);text-decoration:line-through;margin-left:8px;font-size:18px}
.btn{display:inline-block;background:var(--co);color:var(--onCo);font-weight:700;text-decoration:none;padding:12px 22px;border-radius:999px;margin:6px 8px 6px 0}
.btn.alt{background:transparent;color:var(--coText);border:2px solid var(--co)}
.specs{display:grid;grid-template-columns:auto 1fr;gap:4px 16px;font-size:15px;margin:16px 0}.specs dt{color:var(--mute)}.specs dd{margin:0}
ul.feat{padding-left:20px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:16px;margin-top:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden;text-decoration:none;display:flex;flex-direction:column}
.card img{width:100%;aspect-ratio:1;object-fit:cover;display:block}.card div{padding:10px 12px}.card b{color:var(--coText)}
.cats{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.cats a{border:1px solid var(--line);border-radius:999px;padding:6px 14px;text-decoration:none;font-size:14px}
@media (max-width:520px){.grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.card h3{font-size:14px}}
.promo{background:var(--co);color:var(--onCo);text-align:center;font-weight:700;font-size:15px;padding:10px 16px}
.promo a{color:inherit}.promo span{font-weight:600;white-space:nowrap}
.free{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 20px;margin:28px 0 0}
.free h2{margin-top:0}
footer{border-top:1px solid var(--line);padding:20px max(4vw,16px);font-size:14px;color:var(--mute)}
"""


STORE = {}
DESIGNS = 0


def promo_bar(depth):
    """Holiday All-Access bar on every generated page. Hidden in the browser once membershipEnds passes."""
    if not STORE.get("membership"):
        return ""
    end = STORE.get("membershipEnds", "")
    return f"""<div class="promo" id="promo" data-end="{e(end)}"><a href="{depth}#members">Holiday All-Access: all {DESIGNS} designs for {e(STORE.get("membershipPrice", ""))}</a> <span id="promoCd"></span></div>
<script>(function(){{var b=document.getElementById("promo"),c=document.getElementById("promoCd"),end=Date.parse(b.dataset.end);if(!end)return;
function t(){{var ms=end-Date.now();if(ms<=0){{b.remove();return}}var d=Math.floor(ms/864e5),h=Math.floor(ms/36e5)%24;c.textContent="· ends in "+d+" day"+(d===1?"":"s")+", "+h+" hr"}}t();setInterval(t,60000)}})();</script>
"""


def freebie_box():
    """Free design in exchange for an email (Payhip free product). Shown only when LW_STORE.freebie is set."""
    if not STORE.get("freebie"):
        return ""
    name = STORE.get("freebieName") or "a free design"
    return f"""<section class="free"><h2>Get {e(name)} free</h2>
<p>Enter your email at checkout and the STL is yours at no cost. You'll also hear about new drops first.</p>
<a class="btn" href="{e(STORE["freebie"])}" rel="nofollow">Get it free</a></section>"""


def page(title, desc, url, body, image, jsonld, depth="../"):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}">
<link rel="icon" href="{depth}favicon.svg" type="image/svg+xml">
<meta name="theme-color" content="#ff7a00">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Layerwright">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(image)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{e(image)}">
<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/")}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Unbounded:wght@500;700&family=Manrope:wght@400;600;700&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>
{promo_bar(depth)}<header class="top"><a href="{depth}">Layerwright</a><a href="{depth}p/" style="font-family:inherit;font-weight:600">All designs</a></header>
<main class="wrap">
{body}
{freebie_box()}
</main>
<footer>© {date.today().year} Layerwright. Original digital files for 3D printing. <a href="{depth}">Back to the store</a></footer>
</body>
</html>
"""


def card(p, depth):
    img = p["images"][0] if p["images"] else "img/og.jpg"
    return (f'<a class="card" href="{depth}p/{e(p["id"])}.html"><img src="{depth}{e(img)}" alt="{e(p["name"])}" loading="lazy" width="400" height="400">'
            f'<div><h3>{e(p["name"])}</h3><b>{e(p["price"])}</b></div></a>')


def cat_links(depth):
    return '<nav class="cats">' + "".join(f'<a href="{depth}c/{k}.html">{e(v[0])}</a>' for k, v in CATS.items()) + "</nav>"


def product_page(p, by_id, prods):
    cat_name = CATS.get(p["cat"], (p["cat"].title(), ""))[0]
    url = f"{BASE}p/{p['id']}.html"
    imgs = p["images"] or ["img/og.jpg"]
    is_bundle = p.get("bundle")
    if is_bundle:
        title = f"{p['name']} | 3D Print STL Bundle | Layerwright"
    else:
        title = f"{p['name']} STL | Support-Free 3D Print File | Layerwright"
    desc = clip(f"{p['blurb']} {p['price']}, instant download.")

    specs = [("Price", p["price"]), ("Print time", p.get("time")), ("Layer height", p.get("layer")),
             ("Filament", (f"About {p['grams']} g per letter" if p.get("id") == "name_ornament" else f"About {p['grams']} g") if p.get("grams") else None), ("Files", p.get("files")),
             ("Supports", "None needed")]
    spec_html = "".join(f"<dt>{e(k)}</dt><dd>{e(str(v))}</dd>" for k, v in specs if v)

    was = ""
    if is_bundle:
        total = sum(cents(by_id[m]["price"]) for m in p.get("members", []) if m in by_id)
        if total > cents(p["price"]):
            was = f'<span class="was">${total / 100:,.2f}</span>'

    hardware = ""
    if p.get("hardware"):
        rows = "".join(f"<li>{e(h['item'])} ({e(h['qty'])})</li>" for h in p["hardware"])
        hardware = f"<h2>Hardware you'll need</h2><ul>{rows}</ul>"

    members = ""
    if is_bundle and p.get("members"):
        members = "<h2>What's included</h2><div class=\"grid\">" + "".join(card(by_id[m], "../") for m in p["members"] if m in by_id) + "</div>"

    bundles = [b for b in prods if b.get("bundle") and p["id"] in b.get("members", [])]
    upsell = ""
    if bundles:
        b = bundles[0]
        upsell = f'<p>Also in the <a href="{e(b["id"])}.html">{e(b["name"])}</a> for {e(b["price"])}.</p>'

    related = [x for x in prods if x["cat"] == p["cat"] and x["id"] != p["id"] and not x.get("bundle")][:8]
    related_html = ("<h2>More " + e(cat_name) + " designs</h2><div class=\"grid\">" + "".join(card(x, "../") for x in related) + "</div>") if related and not is_bundle else ""

    thumbs = ""
    if len(imgs) > 1:
        thumbs = '<div class="thumbs">' + "".join(f'<img src="../{e(i)}" alt="{e(p["name"])} photo {n + 2}" loading="lazy">' for n, i in enumerate(imgs[1:])) + "</div>"

    body = f"""<p class="crumbs"><a href="../">Store</a> › <a href="../c/{e(p['cat'])}.html">{e(cat_name)}</a> › {e(p['name'])}</p>
<div class="prod">
  <div><img src="../{e(imgs[0])}" alt="{e(p['name'])}, 3D printed" width="800" height="800">{thumbs}</div>
  <div>
    <h1>{e(p['name'])}</h1>
    <div class="price">{e(p['price'])}{was}</div>
    <p>{e(p['blurb'])}</p>
    <a class="btn" href="{e(p['buy'])}" rel="nofollow">Buy and download</a>
    <a class="btn alt" href="../#{e(p['id'])}">View in store</a>
    {upsell}
    <ul class="feat">{''.join(f'<li>{e(f)}</li>' for f in p.get('features', []))}</ul>
    <dl class="specs">{spec_html}</dl>
  </div>
</div>
{hardware}{members}{related_html}
{cat_links('../')}"""

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Product", "name": p["name"], "description": p["blurb"],
             "image": [BASE + i for i in imgs], "url": url, "sku": p["id"],
             "category": "3D printing files", "brand": {"@type": "Brand", "name": "Layerwright"},
             "offers": {"@type": "Offer", "price": f"{cents(p['price']) / 100:.2f}", "priceCurrency": "USD",
                        "availability": "https://schema.org/InStock", "url": url}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Store", "item": BASE},
                {"@type": "ListItem", "position": 2, "name": cat_name, "item": f"{BASE}c/{p['cat']}.html"},
                {"@type": "ListItem", "position": 3, "name": p["name"], "item": url}]},
        ],
    }
    return page(title, desc, url, body, BASE + imgs[0], jsonld)


def cat_page(cat, prods):
    name, desc = CATS[cat]
    items = [p for p in prods if p["cat"] == cat]
    items.sort(key=lambda p: (not p.get("bundle"), p["name"]))
    url = f"{BASE}c/{cat}.html"
    singles = [p for p in items if not p.get("bundle")]
    low = min((cents(p["price"]) for p in singles), default=0)
    body = (f'<p class="crumbs"><a href="../">Store</a> › {e(name)}</p><h1>{e(name)} 3D Print Files</h1>'
            f"<p>{e(desc)} {len(singles)} designs, singles from ${low / 100:.2f}.</p>"
            + cat_links("../") + '<div class="grid">' + "".join(card(p, "../") for p in items) + "</div>")
    img = items[0]["images"][0] if items and items[0]["images"] else "img/og.jpg"
    jsonld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{name} 3D Print Files", "url": url,
              "mainEntity": {"@type": "ItemList", "itemListElement": [
                  {"@type": "ListItem", "position": n + 1, "url": f"{BASE}p/{p['id']}.html"} for n, p in enumerate(items)]}}
    return page(f"{name} 3D Print Files (STL) | Layerwright", clip(desc), url, body, BASE + img, jsonld)


def index_page(prods):
    url = f"{BASE}p/"
    body = ('<p class="crumbs"><a href="../">Store</a> › All designs</p><h1>All Layerwright 3D Print Files</h1>'
            f"<p>{sum(1 for p in prods if not p.get('bundle'))} original, support-free designs. Instant download.</p>"
            + cat_links("../") + '<div class="grid">' + "".join(card(p, "../") for p in prods) + "</div>")
    jsonld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "All Layerwright 3D print files", "url": url}
    return page("All 3D Print Files (STL) | Layerwright", "Every Layerwright design: original, support-free 3D printing files for Gothic decor, gifts for Mom and Dad, kids' toys, holiday decor and jobsite tools.",
                url, body, BASE + "img/og.jpg", jsonld)


def main():
    global STORE, DESIGNS
    prods, STORE = load()
    DESIGNS = sum(1 for p in prods if not p.get("bundle"))
    by_id = {p["id"]: p for p in prods}
    (ROOT / "p").mkdir(exist_ok=True)
    (ROOT / "c").mkdir(exist_ok=True)
    for p in prods:
        (ROOT / "p" / f"{p['id']}.html").write_text(product_page(p, by_id, prods), encoding="utf-8")
    for cat in CATS:
        if any(p["cat"] == cat for p in prods):
            (ROOT / "c" / f"{cat}.html").write_text(cat_page(cat, prods), encoding="utf-8")
    (ROOT / "p" / "index.html").write_text(index_page(prods), encoding="utf-8")

    today = date.today().isoformat()
    urls = [(BASE, "1.0"), (BASE + "p/", "0.8")]
    urls += [(f"{BASE}c/{c}.html", "0.8") for c in CATS if any(p["cat"] == c for p in prods)]
    urls += [(f"{BASE}p/{p['id']}.html", "0.7" if p.get("bundle") else "0.6") for p in prods]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sm += "".join(f"<url><loc>{e(u)}</loc><lastmod>{today}</lastmod><priority>{pr}</priority></url>\n" for u, pr in urls)
    sm += "</urlset>\n"
    (ROOT / "sitemap.xml").write_text(sm, encoding="utf-8")
    print(f"Wrote {len(prods)} product pages, {len(CATS)} collection pages, index and sitemap ({len(urls)} URLs).")


if __name__ == "__main__":
    main()
