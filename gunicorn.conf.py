"""Gunicorn settings read whatever the start command is (gunicorn loads
./gunicorn.conf.py by itself; options on the command line win).

threads: one process answers several requests at once. On Render's free
plan the site runs a single worker on a tenth of a processor: with one
thread, a slow request (a dictionary search, a bot reading many pages, a
photo being read) made every other visitor wait, up to a minute. With
threads, the others are answered while it waits on the database or an API.
With threads > 1 gunicorn uses its "gthread" worker by itself.
"""

threads = 4
