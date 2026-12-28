"""Flask-Mail that does not wait for ever.

smtplib waits without limit for a server that never answers (Render's free
plan drops everything sent to the mail ports): whoever registered looked at
an empty page for minutes, on one of the site's four threads. After
MAIL_TIMEOUT seconds the letter counts as not sent, and the page says so.
"""

import smtplib

from flask import current_app
from flask_mail import Connection, Mail


class _Connection(Connection):

    def configure_host(self):
        kind = smtplib.SMTP_SSL if self.mail.use_ssl else smtplib.SMTP
        host = kind(self.mail.server, self.mail.port, timeout=current_app.config['MAIL_TIMEOUT'])
        if self.mail.use_tls:
            host.starttls()
        if self.mail.username and self.mail.password:
            host.login(self.mail.username, self.mail.password)
        return host


class SiteMail(Mail):

    def connect(self):
        return _Connection(current_app.extensions['mail'])
