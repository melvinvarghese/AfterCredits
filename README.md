# After Credits

A dashboard of the films and series I've watched.

It rebuilds every night from my Excel file, with posters and film details from TMDB.

## Setup

1. Settings → Pages → Source: **GitHub Actions**
2. Settings → Secrets and variables → Actions → new secret `TMDB_API_KEY`
3. Actions → Update dashboard → Run workflow

## Fixing a film

- `data/not_found.csv` lists films with no TMDB match.
- To set one by hand, add its key and TMDB ID to `data/overrides.json`:
  `{"Name|2014|Malayalam": 12345}`
- `data/language_suggestions.csv` suggests languages missing from the Excel file.

This product uses the TMDB API but is not endorsed or certified by TMDB.
