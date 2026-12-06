"""Feature flags service.

Checks flags in the database (managed from staging admin dashboard).
Falls back to config/env var defaults. Cached for 60 seconds.
"""

import os
import time
from functools import lru_cache

from flask import current_app
from flaskblog import db
from flaskblog.models import FeatureFlag


# --- Default flags from config/env -------------------------------------------
# Key: (config_name, description, default_value)
DEFAULT_FLAGS = {
    'translator': ('TRANSLATOR', 'Перекладач (/translator)', True),
    'reader': ('READER', 'Тексти (/text)', True),
    'reading': ('READING', 'Читання (/reading)', True),
    'course_c1': ('COURSE_C1', 'Курс C1 (/c1)', True),
    'phonetics_trainer': ('PHONETICS_TRAINER', 'Тренер фонетики', True),
    'transcription': ('TRANSCRIPTION', 'Транскрипція слів', True),
    'dacco': ('DACCO', 'Словник DACCO', True),
    'apertium_words': ('APERTIUM_WORDS', 'Слова з Apertium', True),
    'senses': ('SENSES', 'Значення слів (SENSES)', True),
    'seo': ('SEO', 'SEO / sitemap', True),
    'faq': ('SHOW_FAQ', 'FAQ сторінка', True),
    'api': ('API_RATE_LIMIT', 'Відкрите API', True),
}


# --- In-memory cache with TTL -----------------------------------------------
_cache = {}  # key -> (value, expiry_time)
_cache_ttl = 60  # seconds


def _config_default(key):
    """Get default value from config/env for a flag key."""
    config_name, _, default = DEFAULT_FLAGS.get(key, (None, '', True))
    if config_name is None:
        return default
    val = current_app.config.get(config_name)
    if val is None:
        return default
    # Handle int config (API_RATE_LIMIT)
    if isinstance(val, int):
        return val > 0
    return str(val).lower() == 'true'


def _load_from_db():
    """Load all flags from DB into a dict: key -> (value, default, environment, description)."""
    flags = FeatureFlag.query.all()
    result = {}
    for f in flags:
        result[f.key] = (f.value, f.default_value, f.environment, f.description)
    return result


def _get_db_flags():
    """Get flags from DB with simple caching."""
    global _cache
    now = time.time()
    if 'all' in _cache and _cache['all'][1] > now:
        return _cache['all'][0]
    db_flags = _load_from_db()
    _cache['all'] = (db_flags, now + _cache_ttl)
    return db_flags


def invalidate_cache():
    """Clear the feature flag cache."""
    global _cache
    _cache.clear()


def is_feature_enabled(key, environment=None):
    """Check if a feature is enabled.

    Args:
        key: Feature flag key (e.g., 'translator', 'reader')
        environment: 'staging' or 'production' or None for current

    Returns:
        True if enabled, False otherwise
    """
    # Determine current environment
    if environment is None:
        environment = 'staging' if current_app.config.get('IS_STAGING') else 'production'

    db_flags = _get_db_flags()

    if key in db_flags:
        value, default, flag_env, _ = db_flags[key]
        # Check if this flag applies to the current environment
        if flag_env != 'both' and flag_env != environment:
            return _config_default(key)
        # Use override if set, else default
        return value if value is not None else default

    # Not in DB: use config/env default
    return _config_default(key)


def get_all_flags(environment=None):
    """Get all feature flags with their current state.

    Returns:
        List of dicts: key, description, default, value, effective, environment, is_overridden
    """
    if environment is None:
        environment = 'staging' if current_app.config.get('IS_STAGING') else 'production'

    db_flags = _get_db_flags()
    result = []

    for key, (config_name, description, default) in DEFAULT_FLAGS.items():
        db_value, db_default, flag_env, db_description = db_flags.get(key, (None, default, 'both', description))

        if flag_env != 'both' and flag_env != environment:
            effective = _config_default(key)
            is_overridden = False
            env_label = f'{flag_env} (not applicable)'
        else:
            effective = db_value if db_value is not None else db_default
            is_overridden = db_value is not None
            env_label = flag_env

        result.append({
            'key': key,
            'description': db_description or description,
            'default': db_default,
            'value': db_value,
            'effective': effective,
            'environment': env_label,
            'is_overridden': is_overridden,
        })

    return result


def set_flag(key, value, environment='both', updated_by_id=None):
    """Set a feature flag override.

    Args:
        key: Feature flag key
        value: True/False/None (None = use default)
        environment: 'staging', 'production', or 'both'
        updated_by_id: User ID who made the change
    """
    if key not in DEFAULT_FLAGS:
        raise ValueError(f'Unknown feature flag: {key}')

    config_name, description, default = DEFAULT_FLAGS[key]

    flag = FeatureFlag.query.filter_by(key=key).first()
    if flag is None:
        flag = FeatureFlag(
            key=key,
            description=description,
            default_value=default,
            environment=environment,
        )
        db.session.add(flag)

    flag.value = value
    flag.environment = environment
    flag.updated_by_id = updated_by_id
    flag.date_updated = db.func.now()  # type: ignore
    db.session.commit()

    invalidate_cache()


def init_feature_flags(app):
    """Initialize default feature flags in the database on startup.

    Creates missing flags with their config/env defaults.
    Silently skips if table doesn't exist yet (e.g., during tests before migrations).
    """
    with app.app_context():
        try:
            # Check if table exists by trying a simple query
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            if 'feature_flag' not in inspector.get_table_names():
                return
        except Exception:
            # If we can't check, assume table doesn't exist
            return

        for key, (config_name, description, default) in DEFAULT_FLAGS.items():
            flag = FeatureFlag.query.filter_by(key=key).first()
            if flag is None:
                # Get actual config value
                config_val = app.config.get(config_name)
                if config_val is None:
                    actual_default = default
                elif isinstance(config_val, int):
                    actual_default = config_val > 0
                else:
                    actual_default = str(config_val).lower() == 'true'

                flag = FeatureFlag(
                    key=key,
                    description=description,
                    default_value=actual_default,
                    value=None,  # Use default
                    environment='both',
                )
                db.session.add(flag)
        db.session.commit()
    invalidate_cache()