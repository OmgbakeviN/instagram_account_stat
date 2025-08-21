# insta_random_probe_smart.py
# requirements:
#   pip install selenium webdriver-manager pandas openpyxl

import re, time, random, string, sys, os, csv, signal
from pathlib import Path
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

# ================== CONFIG ==================
TARGET_VALID = 200
MAX_TRIES    = 3000

# Génération "intelligente"
MIN_LEN      = 3
MAX_LEN      = 20
SLEEP_MIN, SLEEP_MAX = 0.2, 0.7
COOLDOWN_EVERY = 30
COOLDOWN_MIN, COOLDOWN_MAX = 1.0, 2.0

OUTPUT_DIR = Path.cwd() / "out_instagram"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_CSV_ALL   = OUTPUT_DIR / "instagram_random_counts_all.csv"
OUT_CSV_VALID = OUTPUT_DIR / "instagram_random_counts_valid.csv"
OUT_XLSX_VALID= OUTPUT_DIR / "instagram_random_counts_valid.xlsx"

CSV_ALL_FIELDS = ["try_idx","username","profile_url","exists","followers","following","posts","source","error"]

# ================== SEEDS ==================
# Tu peux ajouter un fichier "seeds.txt" (un par ligne) pour enrichir
SEEDS_FILE = Path("seeds.txt")

COMMON_FIRST_FR = [
    "alex", "loic", "paul", "kevin", "kevine", "joseph", "marie", "antoine", "luc", "lucas",
    "nathan", "leo", "thomas", "matheo", "emma", "lea", "ines", "sarah", "anais", "chloe",
    "julien", "louis", "nina", "mohamed", "fatou", "amina", "youssef", "hugo", "noah",
]
COMMON_FIRST_EN = [
    "john","michael","david","james","robert","daniel","andrew","chris","mark","steven",
    "jessica","emily","sophia","olivia","ava","emma","mia","isabella","amelia","harper",
]
COMMON_HANDLES = [
    "official","real","the","its","iam","mr","ms","dr","pro","dev","coder","design","media",
    "studio","labs","tech","daily","news","tv","blog","art","music","fitness","sport","shop",
]

YEAR_SUFFIX = [str(y) for y in range(1985, 2010)] + [str(y)[2:] for y in range(1985, 2010)]  # 1985..2009 + 85..09
NUM_SUFFIX  = [str(n) for n in range(1, 301)]  # 1..300
SEP = ["", "_", ".", "__", "._", "_."]

def load_extra_seeds():
    extra = []
    if SEEDS_FILE.exists():
        for line in SEEDS_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip().lower()
            if line and 3 <= len(line) <= 30:
                extra.append(line)
    return extra

class SmartUsernameGenerator:
    """
    Génère des usernames plausibles en combinant :
    - prénoms FR/EN + handles ("official", "real", ...)
    - séparateurs (_ .)
    - suffixes (années, nombres)
    - permutations prénom + handle, handle + prénom, prénom + prénom, etc.
    Puis fallback vers aléatoire si on épuise les patterns.
    """
    def __init__(self):
        self.pool_first = list(set(COMMON_FIRST_FR + COMMON_FIRST_EN + load_extra_seeds()))
        random.shuffle(self.pool_first)
        self.pool_handles = list(set(COMMON_HANDLES + load_extra_seeds()))
        random.shuffle(self.pool_handles)
        self.patterns = [
            "{first}{sep}{handle}{sep2}{suffix}",       # alex_dev_23
            "{handle}{sep}{first}{sep2}{suffix}",       # dev_alex23
            "{first}{sep}{first2}{sep2}{suffix}",       # alex.loic.2000
            "{first}{sep}{suffix}",                      # alex_2001
            "{first}{sep}{handle}",                      # alex.dev
            "{handle}{sep}{first}",                      # real.alex
            "{first}{sep}{first2}",                      # alex.kevin
        ]
        self.random_alphabet = string.ascii_lowercase + string.digits + "._"
        self._cache = set()

    def _rand_suffix(self):
        # 60%: année, 40%: nombre
        return random.choice(YEAR_SUFFIX) if random.random() < 0.6 else random.choice(NUM_SUFFIX)

    def generate(self):
        # 1) patterns plausibles
        for _ in range(100000):  # grand max
            first = random.choice(self.pool_first)
            first2 = random.choice(self.pool_first)
            handle = random.choice(self.pool_handles)
            sep1 = random.choice(SEP)
            sep2 = random.choice(SEP)
            suffix = self._rand_suffix()
            patt = random.choice(self.patterns)
            u = patt.format(first=first, first2=first2, handle=handle, sep=sep1, sep2=sep2, suffix=suffix)
            u = re.sub(r"\.{2,}", ".", u).strip("._")
            u = re.sub(r"_\._", "_", u)
            u = re.sub(r"__+", "_", u)
            if MIN_LEN <= len(u) <= MAX_LEN and u not in self._cache:
                self._cache.add(u)
                yield u

        # 2) fallback aléatoire “propre”
        while True:
            n = random.randint(6, 12)
            u = "".join(random.choice(self.random_alphabet) for _ in range(n)).strip(".")
            u = re.sub(r"\.{2,}", ".", u)
            if u not in self._cache:
                self._cache.add(u)
                yield u

# ================== SCRAPE LOGIC ==================

def to_number(s):
    if s is None:
        return None
    s = s.strip().lower().replace(" ", "").replace("\u202f","").replace("\xa0","")
    if re.search(r"\d,\d", s) and not re.search(r"\d\.\d", s):
        s = s.replace(",", ".")
    m = re.findall(r"[\d\.]+", s)
    if not m:
        return None
    n = float(m[0])
    if "k" in s: n *= 1_000
    if "m" in s: n *= 1_000_000
    if "b" in s: n *= 1_000_000_000
    return int(round(n))

def parse_meta(content):
    if not content:
        return None, None, None
    txt = content.lower()
    pat_en = r"([\d\.,\s\ukmb]+)\s+followers?,\s*([\d\.,\s\ukmb]+)\s+following,\s*([\d\.,\s\ukmb]+)\s+posts?"
    pat_fr = r"([\d\.,\s\ukmb]+)\s+abonnés?,\s*([\d\.,\s\ukmb]+)\s+abonnements?,\s*([\d\.,\s\ukmb]+)\s+publications?"
    for pat in (pat_en, pat_fr):
        m = re.search(pat, txt)
        if m:
            f1, f2, p = m.groups()
            return to_number(f1), to_number(f2), to_number(p)
    return None, None, None

def page_indicates_missing(driver):
    html = (driver.page_source or "").lower()
    title = (driver.title or "").lower()
    return any([
        "sorry, this page isn't available" in html,
        "page not found" in title,
        "the link you followed may be broken" in html,
    ])

def extract_counts_from_html(html):
    if not html:
        return None, None, None
    html = html.lower()
    pairs = re.findall(r"([\d\.\,kmb\u202f\u00a0]+)\s+(followers?|following|abonnés?|abonnements?|publications?)", html)
    f = g = p = None
    for val, label in pairs:
        n = to_number(val)
        if n is None:
            continue
        if "follower" in label:
            f = n
        elif "abonné" in label:
            f = n if f is None else f
        elif "following" in label or "abonnement" in label:
            g = n
        elif "post" in label or "publication" in label:
            p = n
    return f, g, p

def get_counts_for(driver, username, wait):
    url = f"https://www.instagram.com/{username}/"
    driver.get(url)

    # fermer cookies si possible
    try:
        for _ in range(2):
            for b in driver.find_elements(By.TAG_NAME, "button"):
                t = (b.text or "").strip().lower()
                if any(x in t for x in ["allow all", "accept all", "tout accepter", "autoriser", "accepter tout"]):
                    try:
                        b.click()
                        time.sleep(0.2)
                    except:
                        pass
    except:
        pass

    if page_indicates_missing(driver):
        return False, None, None, None, url, "missing"

    # og:description
    try:
        meta = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "meta[property='og:description']"))
        )
        f, g, p = parse_meta(meta.get_attribute("content"))
        if f is not None or g is not None:
            return True, f, g, p, url, "og:description"
    except:
        pass

    # fallback
    f, g, p = extract_counts_from_html(driver.page_source)
    if f is not None or g is not None:
        return True, f, g, p, url, "html-scan"

    return True, None, None, None, url, "exists-no-counts"

def ensure_csv_all_header():
    if not OUT_CSV_ALL.exists():
        with open(OUT_CSV_ALL, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=CSV_ALL_FIELDS)
            w.writeheader()

def append_csv_all(row):
    with open(OUT_CSV_ALL, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_ALL_FIELDS)
        w.writerow(row)

def main():
    print(f"💾 Dossier de sortie: {OUTPUT_DIR.resolve()}")
    ensure_csv_all_header()

    opts = webdriver.ChromeOptions()
    opts.add_argument("--user-agent=Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    # opts.add_argument("--headless=new")  # si tu veux en arrière-plan

    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=opts)
    wait = WebDriverWait(driver, 12)

    interrupted = {"value": False}
    def handle_sigint(sig, frame):
        interrupted["value"] = True
        print("\n⏹️  Interruption détectée, on termine proprement...")
    signal.signal(signal.SIGINT, handle_sigint)

    gen = SmartUsernameGenerator().generate()
    tries = 0
    valid = 0

    try:
        while valid < TARGET_VALID and tries < MAX_TRIES and not interrupted["value"]:
            tries += 1
            u = next(gen)

            exists = False
            f = g = p = None
            url = ""
            source = ""
            err  = ""

            try:
                exists, f, g, p, url, source = get_counts_for(driver, u, wait)
            except Exception as e:
                err = repr(e)

            append_csv_all({
                "try_idx": tries,
                "username": u,
                "profile_url": url,
                "exists": exists,
                "followers": f,
                "following": g,
                "posts": p,
                "source": source,
                "error": err
            })

            if exists:
                valid += 1
                print(f"[{valid}/{TARGET_VALID} | try {tries}] {u} | followers={f} following={g} source={source} err={bool(err)}")
            else:
                print(f"[try {tries}] {u} | does NOT exist (err={bool(err)})")

            time.sleep(random.uniform(SLEEP_MIN, SLEEP_MAX))
            if tries % COOLDOWN_EVERY == 0:
                time.sleep(random.uniform(COOLDOWN_MIN, COOLDOWN_MAX))

    finally:
        try:
            driver.quit()
        except:
            pass

    # fichiers finaux (valid only)
    try:
        df_all = pd.read_csv(OUT_CSV_ALL)
    except Exception as e:
        print(f"⚠️ Impossible de relire {OUT_CSV_ALL}: {e}")
        sys.exit(1)

    df_valid = df_all[(df_all["exists"] == True) | (df_all["exists"] == "True")].copy()
    df_valid.to_csv(OUT_CSV_VALID, index=False, encoding="utf-8")
    with pd.ExcelWriter(OUT_XLSX_VALID, engine="openpyxl") as w:
        df_valid.to_excel(w, index=False)

    print("\n✅ Terminé.")
    print(f"📄 Toutes les tentatives : {OUT_CSV_ALL.resolve()}")
    print(f"📄 Comptes existants (CSV) : {OUT_CSV_VALID.resolve()}")
    print(f"📊 Comptes existants (XLSX): {OUT_XLSX_VALID.resolve()}")

if __name__ == "__main__":
    main()
