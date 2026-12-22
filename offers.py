#!/usr/bin/env python3
"""bsbosa offers bot: reads discounted products from Egyptian stores and writes offers.json.
Runs every few hours on GitHub Actions. Light on purpose: one request every ~1.5s, ~100 requests per run."""
import json, re, time, sys, html, urllib.request, urllib.parse, hashlib

UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36 bsbosa-offers/1.0"
DELAY = 1.5

# item name in the app -> (Arabic search words, B.TECH category path, words that must appear, words that must not, min price)
WATCH = {
 "ثلاجة": ("ثلاجة", "large-home-appliances/refrigerators", ["ثلاج"], ["فلتر", "حامل", "قاعدة", "منظم", "ميني بار", "مستلزمات"], 9000),
 "ديب فريزر": ("ديب فريزر", "large-home-appliances/deep-freezers", ["فريزر"], ["ثلاجة"], 7000),
 "بوتاجاز": ("بوتاجاز", "large-home-appliances/cookers", ["بوتاجاز"], ["منظم", "خرطوم", "قطع غيار"], 5000),
 "غسالة ملابس أوتوماتيك": ("غسالة ملابس اتوماتيك", "large-home-appliances/washing-machines-dryers", ["غسال"], ["أطباق", "اطباق", "نصف", "مجفف", "حامل", "قاعدة"], 9000),
 "غسالة أطباق": ("غسالة اطباق", "large-home-appliances/dishwashers", ["أطباق", "اطباق"], ["ملابس", "منظف", "أقراص"], 9000),
 "مجفف ملابس": ("مجفف ملابس", None, ["مجفف"], ["شعر"], 9000),
 "سخان مياه": ("سخان مياه", "small-home-appliances/water-heaters", ["سخان"], ["مرشح", "قطع"], 2000),
 "شفاط مطبخ": ("شفاط مطبخ", "large-home-appliances/built-in-hoods", ["شفاط"], [], 2000),
 "ميكروويف": ("ميكروويف", "small-home-appliances/microwaves-ovens", ["ميكرو"], ["حامل", "رف"], 2500),
 "فرن كهربائي": ("فرن كهربائي", None, ["فرن"], ["ميكرو", "بلت", "بوتاجاز"], 2000),
 "تكييف": ("تكييف سبليت", "large-home-appliances/air-conditioners", ["تكييف"], ["ريموت", "حامل", "قاعدة", "منظم"], 12000),
 "مروحة سقف": ("مروحة سقف", None, ["سقف"], [], 800),
 "مروحة استاند": ("مروحة استاند", None, ["مروحة"], ["سقف"], 800),
 "كولدير مياه": ("كولدير مياه", "small-home-appliances/water-dispensers", ["مياه"], ["فلتر", "شمعة"], 2500),
 "خلاط": ("خلاط", "small-home-appliances/blenders-mixers", ["خلاط"], ["حنفية", "قطع"], 900),
 "كبة / محضر طعام": ("محضر طعام", "small-home-appliances/food-processors-grinders", ["محضر", "كبة"], [], 1500),
 "عجان كهربائي": ("عجان", "small-home-appliances/kitchen-machines", ["عجان", "عجين"], [], 3500),
 "ماكينة قهوة": ("ماكينة قهوة", "small-home-appliances/kettles-coffee-makers", ["قهوة"], ["كبسول", "فلاتر", "مطحنة يدوية"], 1500),
 "قلاية هوائية (إير فراير)": ("قلاية هوائية", "small-home-appliances/fryers", ["هوائي", "اير فراير", "إير فراير", "فراير"], ["ورق"], 1800),
 "حلة ضغط كهربائية": ("حلة ضغط كهربائية", None, ["ضغط"], [], 1500),
 "مكنسة كهربائية": ("مكنسة كهربائية", "small-home-appliances/vacuum-cleaners", ["مكنس"], ["روبوت", "أكياس", "فلتر"], 1800),
 "مكنسة روبوت": ("مكنسة روبوت", None, ["روبوت"], [], 5000),
 "مكواة بخار": ("مكواة بخار", "small-home-appliances/irons", ["مكوا"], ["شعر", "طاولة", "ترابيزة"], 600),
 "شاشة تليفزيون الصالة": ("شاشة سمارت 55 بوصة", "tvs-projectors/televisions", ["شاشة", "تلفزيون", "تليفزيون"], ["حامل", "ريموت", "كمبيوتر", "جيمينج"], 12000),
 "شاشة غرفة النوم": ("شاشة سمارت 43 بوصة", None, ["شاشة", "تلفزيون", "تليفزيون"], ["حامل", "ريموت", "كمبيوتر"], 6000),
 "ساوند بار / مسرح منزلي": ("ساوند بار", "tvs-projectors/tv-audio", ["ساوند", "مسرح"], [], 2000),
 "طقم حلل جرانيت": ("طقم حلل جرانيت", None, ["طقم"], [], 2500),
 "طقم حلل استانلس": ("طقم حلل استانلس", None, ["طقم"], [], 2500),
 "مرتبة": ("مرتبة سرير", None, ["مرتب"], ["أطفال", "اطفال", "مخدة", "واقي"], 3000),
}

# expected prices from the app: offers above 2.5x this are skipped (wrong size / luxury models)
EXP = {"ثلاجة": 30000, "ديب فريزر": 22000, "بوتاجاز": 11000, "غسالة ملابس أوتوماتيك": 22000, "غسالة أطباق": 28000, "مجفف ملابس": 30000, "سخان مياه": 6500, "شفاط مطبخ": 5500, "ميكروويف": 4800, "فرن كهربائي": 4500, "تكييف": 28000, "مروحة سقف": 2200, "مروحة استاند": 2000, "كولدير مياه": 6000, "خلاط": 2200, "كبة / محضر طعام": 3500, "عجان كهربائي": 9000, "ماكينة قهوة": 4500, "قلاية هوائية (إير فراير)": 4300, "حلة ضغط كهربائية": 4000, "مكنسة كهربائية": 4500, "مكنسة روبوت": 12000, "مكواة بخار": 1600, "شاشة تليفزيون الصالة": 20000, "شاشة غرفة النوم": 9000, "ساوند بار / مسرح منزلي": 6000, "طقم حلل جرانيت": 8000, "طقم حلل استانلس": 7000, "مرتبة": 9000}

def log(*a): print(*a, file=sys.stderr, flush=True)

def req(url, data=None, headers=None):
    h = {"User-Agent": UA, "Accept-Language": "ar,en;q=0.8"}
    h.update(headers or {})
    r = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(r, timeout=40) as f:
        return f.read().decode("utf-8", "replace")

def ok_title(t, need, avoid):
    return any(w in t for w in need) and not any(w in t for w in avoid)

def mk(store, item, title, price, old, url, img=""):
    price, old = int(round(float(price))), int(round(float(old or 0)))
    if not price or old <= price: return None
    if price > EXP.get(item, 10**9) * 2.5: return None
    pct = round((old - price) * 100 / old)
    if pct < 5 or old - price < 150: return None
    oid = hashlib.md5(f"{store}|{url}|{price}".encode()).hexdigest()[:12]
    return {"id": oid, "store": store, "item": item, "title": title.strip()[:140], "price": price, "old": old,
            "pct": pct, "url": url, "img": img}

# ---------- B.TECH (Next.js page data) ----------
def btech_items(path):
    s = req("https://btech.com/ar/" + path)
    ch = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', s, re.S)
    t = "".join(json.loads('"' + c + '"') for c in ch)
    i = t.find('{"items":[')
    if i < 0: return []
    o, _ = json.JSONDecoder().raw_decode(t[i:])
    return o.get("items", [])

def btech_offer(x, item, need, avoid, minp):
    if not x.get("is_in_stock", True): return None
    title = x.get("name", "")
    if not ok_title(title, need, avoid): return None
    p = x.get("price") or {}
    fin = p.get("final_price") or 0
    old = max(p.get("base_price") or 0, fin + (x.get("price_drop_amount") or 0))
    if fin < minp: return None
    th = x.get("thumbnail_url") or ""
    img = th if th.startswith("http") else ""  # B.TECH builds image links in the browser; we skip them
    return mk("بي تك", item, title, fin, old, "https://btech.com/ar/p/" + x.get("slug", ""), img)

def scrape_btech():
    out = []
    for item, (q, path, need, avoid, minp) in WATCH.items():
        if not path: continue
        try:
            for x in btech_items("c/" + path):
                o = btech_offer(x, item, need, avoid, minp)
                if o: out.append(o)
        except Exception as e: log("btech", item, e)
        time.sleep(DELAY)
    # the "hot offers" collection: match each product to an item by its title
    try:
        for x in btech_items("collection/LIVE"):
            for item, (q, path, need, avoid, minp) in WATCH.items():
                o = btech_offer(x, item, need, avoid, minp)
                if o: out.append(o); break
    except Exception as e: log("btech LIVE", e)
    return out

# ---------- Raneen (site search JSON) ----------
def scrape_raneen():
    out = []
    for item, (q, path, need, avoid, minp) in WATCH.items():
        try:
            s = req("https://www.raneen.com/ar/vertex/search/query/?q=" + urllib.parse.quote(q),
                    headers={"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"})
            for x in json.loads(s).get("products", []):
                if x.get("availability") not in (None, "IN_STOCK"): continue
                title = x.get("title", "")
                if not ok_title(title, need, avoid) or (x.get("price") or 0) < minp: continue
                o = mk("رنين", item, title, x.get("price") or 0, x.get("originalPrice") or 0, x.get("url", ""), (x.get("imageUrl") or "").split("?")[0])
                if o: out.append(o)
        except Exception as e: log("raneen", item, e)
        time.sleep(DELAY)
    return out

# ---------- El Araby (offers pages, HTML) ----------
ARABY_PAGES = ["offers-and-discounts", "offers-and-discounts?p=2", "offers-and-discounts?p=3",
               "offers-and-discounts/promotions"]
def araby_page(path):
    sep = "&" if "?" in path else "?"
    s = req("https://www.elarabygroup.com/ar/" + path + sep + "product_list_limit=36")
    out = []
    for b in s.split('class="product-item-info"')[1:]:
        b = b[:9000]
        a = re.search(r'class="product-item-link"\s+href="([^"]+)">\s*([^<]+)', b)
        f = re.search(r'data-price-amount="([\d.]+)" data-price-type="finalPrice"', b)
        o = re.search(r'data-price-amount="([\d.]+)" data-price-type="oldPrice"', b)
        im = re.search(r'product-image-photo[^>]*?src="([^"]+)"', b) or re.search(r'src="([^"]+)"[^>]*product-image-photo', b)
        if a and f and o:
            out.append((html.unescape(a.group(2)).strip(" ."), a.group(1), f.group(1), o.group(1), im.group(1) if im else ""))
    return out

def scrape_araby():
    out = []
    for path in ARABY_PAGES:
        try:
            for title, url, fin, old, img in araby_page(path):
                for item, (q, _p, need, avoid, minp) in WATCH.items():
                    if ok_title(title, need, avoid) and float(fin) >= minp:
                        o = mk("العربي", item, title, fin, old, url, img)
                        if o: out.append(o)
                        break
        except Exception as e: log("araby", path, e)
        time.sleep(DELAY)
    return out

def main(path="offers.json"):
    stores, allo = {}, []
    for name, fn in (("بي تك", scrape_btech), ("رنين", scrape_raneen), ("العربي", scrape_araby)):
        try: r = fn()
        except Exception as e: log(name, "failed", e); r = []
        stores[name] = len(r); allo += r; log(name, len(r))
    # dedupe, then keep the best 4 per item per store (biggest saving first)
    seen, best = set(), {}
    for o in sorted(allo, key=lambda o: -(o["old"] - o["price"])):
        if o["id"] in seen: continue
        seen.add(o["id"])
        k = (o["item"], o["store"])
        if len(best.setdefault(k, [])) < 4: best[k].append(o)
    offers = sorted((o for v in best.values() for o in v), key=lambda o: -o["pct"])
    if not offers:
        log("no offers found; keeping the old file"); return 1
    json.dump({"t": int(time.time()), "stores": stores, "offers": offers}, open(path, "w"), ensure_ascii=False, indent=0)
    log("wrote", len(offers), "offers")
    return 0

if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
