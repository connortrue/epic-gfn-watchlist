"""Free game tracker: one page for free and included games across services.

Split in three:

  promises.py  when a game is promised until, how many days that is, and the
               play order. Pure functions, no network.
  sources.py   one fetcher per service. Each returns rows plus a record of
               what it read, so the page can say where a date came from.
  render.py    the HTML page. Static, no JavaScript, readable at 390px.

fetch_free_games.py writes data/free-games.json. build_site.py turns that file
into site/index.html. The two steps are separate so a schedule only has to run
the fetch, and the build never touches the network.
"""
