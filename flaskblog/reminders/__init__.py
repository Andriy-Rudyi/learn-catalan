"""Reading reminders (/reading-reminder): every day, on chosen days of the
week, every other week or once a month, at the reader's own hour.

schedule.py counts the next time, routes.py is the page, send.py notices
which reminders are due and sends them: as a notification of the browser
(push.py) and, where the site has the bot's token, in Telegram. The same
schedule can also be put into the reader's calendar, which needs nothing
from the site.
"""
