"""Deleting an account (the privacy policy's right to erasure): the person's
own rows go with it, what they gave the site stays without their name."""

import os

from flask import current_app
from sqlalchemy import inspect

from flaskblog import db
from flaskblog.models import User


def delete_account(user):
    """Delete *user*: its words, notes, AI keys, posts and comments go with
    it (the relationships of User), rows that only name it (a suggestion's
    author, the last editor of a translation) keep their content and lose
    the name, and any other row of its own goes too."""
    own = {relation.mapper.local_table.name for relation in inspect(User).relationships}
    for table in db.metadata.sorted_tables:
        if table.name in own:
            continue
        for column in table.columns:
            if not any(key.column.table.name == 'user' for key in column.foreign_keys):
                continue
            if column.nullable:
                db.session.execute(table.update().where(column == user.id).values({column.name: None}))
            else:
                db.session.execute(table.delete().where(column == user.id))
    picture = user.image_file
    db.session.delete(user)
    db.session.commit()
    if picture and picture != 'default.jpg':
        path = os.path.join(current_app.root_path, 'static', 'profile_pics', os.path.basename(picture))
        if os.path.isfile(path):
            os.remove(path)
