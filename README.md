# After Credits

A dashboard of the films and series I've watched.

It rebuilds every night from my Excel file, with posters and film details from TMDB.

## Setup

1. Settings → Pages → Source: **GitHub Actions**
2. Settings → Secrets and variables → Actions → new secret `TMDB_API_KEY`
3. Actions → Update dashboard → Run workflow

## Movie Data Manager

A local browser utility is available at `tools/movie-data-manager.html`. Download the HTML file and open it in a browser to review the generated `data/movie_catalog.csv`, search any movie in the archive, replace an incorrect or missing TMDB ID, and export an updated `overrides.json`.

The utility runs locally and does not write to GitHub or expose the TMDB API key. Commit the exported file as `data/overrides.json`, then run the **Update dashboard** workflow. Check the movie title and release year on TMDB before applying an ID.

## Ratings

- New diary entries with a rating are read from the Letterboxd feed every night.
- For older or changed ratings, upload `ratings.csv` from a Letterboxd export to the `data` folder. Upload only that file, not the ZIP.

## Fixing a film

- `data/not_found.csv` lists films with no TMDB match.
- To set one by hand, add its key and TMDB ID to `data/overrides.json`:
  `{"Name|2014|Malayalam": 12345}`
- `data/language_suggestions.csv` suggests languages missing from the Excel file.

The dashboard includes a custom After Credits favicon.\n\nThis product uses the TMDB API but is not endorsed or certified by TMDB.
