# Whats on

Whats on is a lightweight TV-show finder powered by the public [TVMaze API](https://www.tvmaze.com/api). Search by show title and narrow the matches by genre or minimum rating, or select either filter by itself to browse without a title. Filter-only browsing uses the first page of the TVMaze show catalog; rating-based results prioritize genres from saved shows, followed by rating. Save a show directly from its search result, or select it to open a details side panel while keeping the result list in place. Your saved shows remain in a sticky collection sidebar on desktop and move above the content on smaller screens.

The TVMaze public API does not include review text, so the app says so rather than generating or mislabeling reviews. Recommendations are picked from the first page of the TVMaze show catalog by shared genres and rating.

Save favourite shows from their details panel. Favourites can be reopened or removed from the collection and are stored locally in the current browser using `localStorage`; they are not synced between devices.

## Run locally

From this directory, start a local web server:

```powershell
python -m http.server 8000
```

Open [http://localhost:8000](http://localhost:8000) in a browser. The app uses browser `fetch` calls to TVMaze and requires an internet connection.

TVMaze data is subject to [TVMaze's terms](https://www.tvmaze.com/terms-of-use).
