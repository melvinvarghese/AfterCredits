# After Credits

A dashboard of the films and series I've watched.

It rebuilds every night from my Excel file, with posters and film details from TMDB.

## Setup

1. Settings → Pages → Source: **GitHub Actions**
2. Settings → Secrets and variables → Actions → new secret `TMDB_API_KEY`
3. Actions → Update dashboard → Run workflow

## Ratings

- New diary entries with a rating are read from the Letterboxd feed every night.
- For older or changed ratings, upload `ratings.csv` from a Letterboxd export to the `data` folder. Upload only that file, not the ZIP.

## Fixing a film

- `data/not_found.csv` lists films with no TMDB match.
- To set one by hand, add its key and TMDB ID to `data/overrides.json`:
  `{"Name|2014|Malayalam": 12345}`
- `data/language_suggestions.csv` suggests languages missing from the Excel file.

This product uses the TMDB API but is not endorsed or certified by TMDB.
