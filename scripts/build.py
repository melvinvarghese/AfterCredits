"""Build the dashboard: read the Excel file from Drive, add TMDB details, write site/index.html."""
import csv, io, json, os, re, shutil, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import xml.etree.ElementTree as ET
import openpyxl

ROOT = Path(__file__).resolve().parent.parent
FILE_ID = "1XdXySso_dVrbOoSGYpbU9GQ9uzvYFv1j"
KEY = os.environ.get("TMDB_API_KEY", "").strip()
NOW = int(time.time())
DAY = 86400
SPELLING = {"indonasian": "Indonesian", "indonesia": "Indonesian", "chineese": "Chinese",
            "malayalm": "Malayalam", "sweedish": "Swedish", "poland": "Polish", "ukranian": "Ukrainian"}
CODES = {"ml": "Malayalam", "ta": "Tamil", "hi": "Hindi", "te": "Telugu", "kn": "Kannada", "en": "English",
         "ko": "Korean", "ja": "Japanese", "zh": "Chinese", "cn": "Cantonese", "fr": "French", "es": "Spanish",
         "de": "German", "it": "Italian", "th": "Thai", "mr": "Marathi", "ru": "Russian", "id": "Indonesian",
         "da": "Danish", "no": "Norwegian", "sv": "Swedish", "fa": "Iranian", "ar": "Arabic", "nl": "Dutch",
         "gu": "Gujarati", "pl": "Polish", "uk": "Ukrainian", "el": "Greek"}


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def read_workbook():
    local = os.environ.get("XLSX_PATH")
    if local:
        raw = Path(local).read_bytes()
    else:
        url = f"https://drive.google.com/uc?export=download&id={FILE_ID}"
        raw = urllib.request.urlopen(url, timeout=60).read()
    if not raw.startswith(b"PK"):
        raise SystemExit("Drive did not return an Excel file. Check that anyone with the link can view it.")
    book = openpyxl.load_workbook(io.BytesIO(raw), data_only=True, read_only=True)
    movies, series = [], []
    for sheet in book:
        is_tv = sheet.title.startswith("TV")
        year = re.match(r"\d{4}", sheet.title)
        if not is_tv and not year:
            continue
        for row in list(sheet.iter_rows(values_only=True))[1:]:
            row = list(row) + [None] * 5
            name = str(row[1] or "").strip()
            if not name:
                continue
            number = lambda v: v if isinstance(v, (int, float)) else None
            if is_tv:
                series.append([name, number(row[2]), number(row[4])])
                continue
            lang = str(row[3] or "").strip()
            lang = SPELLING.get(lang.lower(), lang.title()) or "Not entered"
            released = int(row[2]) if isinstance(row[2], (int, float)) else None
            movies.append([name, released, lang, int(year.group())])
    if not movies:
        raise SystemExit("No movies found in the Excel file.")
    return movies, series


def api(path, **params):
    headers = {"Accept": "application/json"}
    if len(KEY) > 40:  # read access token
        headers["Authorization"] = f"Bearer {KEY}"
    else:
        params["api_key"] = KEY
    url = f"https://api.themoviedb.org/3/{path}?{urllib.parse.urlencode(params)}"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as error:
            if error.code in (401, 404) or attempt == 3:
                raise
        except OSError:
            if attempt == 3:
                raise
        time.sleep(2 ** attempt)


def simple(text):
    return re.sub(r"[\W_]+", "", (text or "").lower())


def find(name, year, lang):
    for extra in ([{"primary_release_year": year}, {}] if year else [{}]):
        results = api("search/movie", query=name, **extra).get("results", [])
        good = []
        for item in results:
            released = (item.get("release_date") or "")[:4]
            if year and (not released or abs(int(released) - year) > 1):
                continue
            exact = simple(name) in (simple(item.get("title")), simple(item.get("original_title")))
            same_lang = CODES.get(item.get("original_language")) == lang
            if lang != "Not entered" and not same_lang and not exact:
                continue
            good.append((same_lang, exact, item.get("popularity", 0), item["id"]))
        if good:
            return max(good)[3]
    return None


def details(key, override):
    name, year, lang = key.rsplit("|", 2)
    try:
        movie_id = override or find(name, int(year) if year != "None" else None, lang)
        if not movie_id:
            return key, {"at": NOW}
        d = api(f"movie/{movie_id}", append_to_response="credits")
    except urllib.error.HTTPError as error:
        if error.code == 401:
            raise SystemExit("TMDB rejected the key. Check the TMDB_API_KEY secret.")
        return key, None
    except OSError:
        return key, None
    director = ", ".join(c["name"] for c in d["credits"]["crew"] if c["job"] == "Director")
    return key, {"at": NOW, "id": movie_id, "poster": d.get("poster_path"),
                 "genres": [g["name"] for g in d.get("genres", [])], "runtime": d.get("runtime"),
                 "director": director, "lang": CODES.get(d.get("original_language"))}


def enrich(keys):
    cache, overrides = load("tmdb.json"), load("overrides.json")
    # TMDB data may not be kept longer than six months.
    cache = {k: v for k, v in cache.items() if k in keys and NOW - v["at"] < 175 * DAY}
    if KEY:
        def stale(k):
            v = cache.get(k)
            if not v:
                return True
            if k in overrides and v.get("id") != overrides[k]:
                return True
            return NOW - v["at"] > (150 if "id" in v else 30) * DAY
        todo = [k for k in keys if stale(k)]
        print(f"Looking up {len(todo)} films")
        with ThreadPoolExecutor(6) as pool:
            for key, value in pool.map(lambda k: details(k, overrides.get(k)), todo):
                if value:
                    cache[key] = value
    else:
        print("No TMDB_API_KEY set: building without posters and genres")
    text = json.dumps(cache, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    (ROOT / "data" / "tmdb.json").write_text(text + "\n", encoding="utf-8")
    return cache


FEED = "https://letterboxd.com/melvin_varghese/rss/"


def update_ratings():
    """Merge an uploaded ratings.csv and the Letterboxd feed into ratings.json."""
    saved = {}
    for key, value in load("ratings.json").items():
        name, year = key.rsplit("|", 1)
        saved[(simple(name), year)] = (name, value)

    upload = ROOT / "data" / "ratings.csv"
    if upload.exists():
        with open(upload, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if row.get("Name") and row.get("Rating"):
                    saved[(simple(row["Name"]), row.get("Year"))] = (row["Name"], float(row["Rating"]))
        upload.unlink()  # used once, so it cannot overwrite newer ratings later

    try:
        raw = os.environ.get("FEED_PATH")
        if raw:
            raw = Path(raw).read_bytes()
        else:
            request = urllib.request.Request(FEED, headers={"User-Agent": "AfterCredits"})
            raw = urllib.request.urlopen(request, timeout=30).read()
        ns = "{https://letterboxd.com}"
        count = 0
        for item in reversed(list(ET.fromstring(raw).iter("item"))):  # newest wins
            name, year, rating = (item.findtext(ns + tag) for tag in ("filmTitle", "filmYear", "memberRating"))
            if name and year and rating:
                saved[(simple(name), year)] = (name, float(rating))
                count += 1
        print(f"Read {count} ratings from the Letterboxd feed")
    except (OSError, ET.ParseError, ValueError) as error:
        print(f"::warning::Letterboxd feed not read: {error}")

    out = {f"{name}|{year}": value for (_, year), (name, value) in saved.items()}
    (ROOT / "data" / "ratings.json").write_text(
        json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def main():
    update_ratings()
    movies, series = read_workbook()
    logged = {(simple(m[0]), m[1]) for m in movies}
    earlier = [[n, y, "Not entered", 0] for n, y in load("earlier.json") if (simple(n), y) not in logged]
    movies = earlier + movies
    ratings = {}
    for key, value in load("ratings.json").items():
        name, year = key.rsplit("|", 1)
        ratings[(simple(name), year)] = value
    keys = [f"{m[0]}|{m[1]}|{m[2]}" for m in movies]
    cache = enrich(set(keys))
    rows, missing, suggested = [], [], []
    for (name, year, lang, watched), key in zip(movies, keys):
        info = cache.get(key, {})
        if info and "id" not in info:
            missing.append([key, name, year, lang, watched or "Earlier"])
        if lang == "Not entered" and info.get("lang"):
            if watched:  # logged films stay blank until confirmed in Excel
                suggested.append([name, year, watched, info["lang"]])
            else:
                lang = info["lang"]
        rows.append([name, year, lang, watched, ratings.get((simple(name), str(year))),
                     info.get("poster"), info.get("genres", []), info.get("runtime"), info.get("director"), info.get("id")])
    catalog = [[key, name, year or "", lang, watched or "", info.get("id", ""), info.get("poster") or ""]
               for (name, year, lang, watched), key in zip(movies, keys)
               for info in [cache.get(key, {})]]
    with open(ROOT / "data" / "movie_catalog.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["Key", "Name", "Released", "Language", "Watched", "TMDB_ID", "Poster"]] +
                                sorted(catalog, key=lambda row: str(row[1]).casefold()))
    for filename, head, content in (("not_found.csv", ["Key", "Name", "Released", "Language", "Watched"], missing),
                                    ("language_suggestions.csv", ["Name", "Released", "Watched", "Suggested"], suggested)):
        with open(ROOT / "data" / filename, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([head] + sorted(content, key=str))
    site = ROOT / "site"
    site.mkdir(exist_ok=True)
    data = json.dumps({"m": rows, "t": series}, ensure_ascii=False).replace("<", "\\u003c")
    page = (ROOT / "scripts" / "template.html").read_text(encoding="utf-8").replace("__DATA__", data)
    (site / "index.html").write_text(page, encoding="utf-8")
    if (ROOT / "assets" / "tmdb.svg").exists():
        shutil.copy(ROOT / "assets" / "tmdb.svg", site / "tmdb.svg")
    if (ROOT / "assets" / "favicon.svg").exists():
        shutil.copy(ROOT / "assets" / "favicon.svg", site / "favicon.svg")
    print(f"{len(rows)} films, {len(series)} series, {len(missing)} not found on TMDB")


if __name__ == "__main__":
    main()
