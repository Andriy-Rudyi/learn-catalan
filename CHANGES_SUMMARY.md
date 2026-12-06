# Admin Dashboard with Feature Flags - Changes Summary

**Date:** 2026-12-06  
**Branch:** dev  
**Workspace:** `/d/langsite-workspace/learn-catalan-admin`

---

## Overview

Implemented a feature flag system with an admin dashboard that:
- Is **only visible on staging** (laptop server with `IS_STAGING=true`)
- Controls features for **both staging and production** (shared Neon DB)
- Allows instant toggle of features without deploy
- Supports environment-specific flags (staging/production/both)

---

## New Files

### 1. `flaskblog/models.py` - FeatureFlag Model
```python
class FeatureFlag(db.Model):
    __tablename__ = 'feature_flag'
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(50), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    default_value = db.Column(db.Boolean, nullable=False, default=True)
    value = db.Column(db.Boolean, nullable=True)  # None = use default
    environment = db.Column(db.String(20), nullable=False, default='both')
    date_created = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    date_updated = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    updated_by_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)
    updated_by = db.relationship('User', foreign_keys=[updated_by_id])

    @property
    def effective_value(self):
        return self.value if self.value is not None else self.default_value

    @property
    def is_overridden(self):
        return self.value is not None
```

### 2. `migrations/versions/65650e026dab_add_feature_flag_table.py`
Alembic migration creating the `feature_flag` table with unique index on `key`.

### 3. `flaskblog/features.py` - Feature Flag Service
```python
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

# Key functions:
# - is_feature_enabled(key, environment=None) -> bool
# - get_all_flags(environment=None) -> List[dict]
# - set_flag(key, value, environment='both', updated_by_id=None)
# - init_feature_flags(app) - called on startup
# - invalidate_cache() - clears 60s TTL cache
```

### 4. `flaskblog/admin/views.py` - FeatureFlagView
Flask-Admin ModelView with:
- Custom list template with Bootstrap toggle switches
- AJAX endpoints: `/toggle/<id>`, `/reset/<id>`
- Bulk actions: enable, disable, reset
- Column formatters for badges
- Only registered when `IS_STAGING=true`

### 5. `flaskblog/templates/admin/feature_flag_list.html`
Custom template with:
- Toggle switches (CSS-only, no JS libraries)
- Real-time AJAX updates
- Toast notifications
- Visual badges for default/override/effective values
- Environment badge (both/staging/production)

---

## Modified Files

### `flaskblog/config.py`
```python
# Module level
IS_STAGING = os.getenv('IS_STAGING', 'False') == 'True'

# Config class
IS_STAGING = os.getenv('IS_STAGING', 'False') == 'True'
```

### `flaskblog/__init__.py`
```python
from flaskblog import features
features.init_feature_flags(app)
```

### `flaskblog/admin/routes.py`
```python
if app.config.get('IS_STAGING'):
    from flaskblog.admin.views import FeatureFlagView
    admin.add_view(FeatureFlagView(FeatureFlag, db.session, name='Feature Flags', endpoint='feature_flags'))
```

### Route Updates (config.get → is_feature_enabled)

| File | Before | After |
|------|--------|-------|
| `flaskblog/translator/routes.py` | `current_app.config.get('TRANSLATOR', True)` | `is_feature_enabled('translator')` |
| `flaskblog/reader/routes.py` | `current_app.config.get('READER', True)` / `READING` | `is_feature_enabled('reader')` / `is_feature_enabled('reading')` |
| `flaskblog/course/routes.py` | `current_app.config.get('COURSE_C1', True)` | `is_feature_enabled('course_c1')` |
| `flaskblog/phonetics/routes.py` | `current_app.config.get('PHONETICS_TRAINER', True)` | `is_feature_enabled('phonetics_trainer')` |
| `flaskblog/vocabulary/routes.py` | `current_app.config.get('SENSES')` / `DACCO` | `is_feature_enabled('senses')` / `is_feature_enabled('dacco')` |
| `flaskblog/vocabulary/service.py` | `current_app.config.get(flag, True)` in `shown()` | `is_feature_enabled(flag)` |
| `flaskblog/seo.py` | `current_app.config.get('SEO')` | `is_feature_enabled('seo')` |
| `flaskblog/main/routes.py` | `current_app.config.get('SHOW_FAQ')` | `is_feature_enabled('faq')` |
| `flaskblog/api/routes.py` | `current_app.config.get('API_RATE_LIMIT', 120)` | Check `is_feature_enabled('api')` first |

---

## Deployment Steps

### On Laptop (Staging):
1. Add to `/etc/langsite/env`:
   ```
   IS_STAGING=true
   ```
2. Run migration:
   ```bash
   flask db upgrade
   ```
3. Deploy code (auto via `langsite-update.timer`)

### On Production:
1. Run migration:
   ```bash
   flask db upgrade
   ```
2. Deploy code (auto)
3. **No** `IS_STAGING` env var needed

---

## Usage

1. Log in as admin (`Andriy`) on laptop staging site
2. Navigate to `/admin/feature_flags/`
3. Toggle switches to enable/disable features
4. Changes apply to **both staging and production** instantly (shared DB)
5. Use "Environment" column to target specific environment:
   - `both` - everywhere
   - `staging` - laptop only
   - `production` - prod only
6. Reset button → back to config/env default

---

## Testing Results

- ✅ App starts successfully
- ✅ 12 feature flags auto-created on startup
- ✅ `is_feature_enabled(key)` works for all flags
- ✅ `set_flag()` overrides work (True/False/None)
- ✅ Environment-specific flags work
- ✅ Cache invalidation (60s TTL) works
- ✅ All 19 existing route tests pass

---

## UI Improvements (2026-12-06, commit 980ca25)

**Problem:** Buttons disabled when no override existed; terrible UI; no per-flag environment control; no bulk actions.

**Solution:** Complete template rewrite + 3 new backend endpoints.

### Template (`flaskblog/templates/admin/feature_flag_list.html`)
- **Always-enabled toggles** — first click creates override
- **Reset button** only active when override exists
- **Inline environment selector** per row (Both / Staging / Production)
- **Search/filter** — real-time by key/description
- **Bulk actions** — Enable All / Disable All / Reset All (filtered results)
- **Toast notifications** — success/error/info, auto-dismiss, dismissible
- **Keyboard accessible** — Space/Enter on toggles, proper ARIA labels
- **Modern responsive design** — CSS variables, dark mode, mobile-friendly
- **Loading states** — visual feedback on all async actions
- **No external JS deps** — only Google Fonts CSS

### Backend (`flaskblog/admin/views.py`)
| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/set_env/<id>` | POST | Change flag environment (preserves override) |
| `/get/<id>` | GET | Fetch single flag state (for bulk refresh) |
| `/bulk/<enable\|disable\|reset>` | POST | Bulk operations on comma-separated IDs |

All endpoints: admin auth, CSRF protected, JSON responses, cache invalidation.

---

## Files Changed Summary

```
Modified (15):
  flaskblog/__init__.py                    +3
  flaskblog/admin/routes.py                +8
  flaskblog/admin/views.py                 +135  (3 new AJAX endpoints)
  flaskblog/api/routes.py                  +4
  flaskblog/config.py                      +8
  flaskblog/course/routes.py               +3
  flaskblog/main/routes.py                 +4
  flaskblog/models.py                      +35
  flaskblog/phonetics/routes.py            +3
  flaskblog/reader/routes.py               +7
  flaskblog/seo.py                         +3
  flaskblog/templates/admin/feature_flag_list.html  +666/-294  (UI rewrite)
  flaskblog/translator/routes.py           +3
  flaskblog/vocabulary/routes.py           +5
  flaskblog/vocabulary/service.py          +8

New (5):
  ADMIN_DASHBOARD_PLAN.md
  flaskblog/admin/views.py
  flaskblog/features.py
  flaskblog/templates/admin/feature_flag_list.html
  migrations/versions/65650e026dab_add_feature_flag_table.py

New (1, docs):
  UI_IMPROVEMENTS_SUMMARY.md

Total: 21 files, ~1000 lines added
```

---

## Quick Test Commands

```bash
cd /d/langsite-workspace/learn-catalan-admin

# Test app startup
/d/fcc/uv-bin/uv run python -c "from flaskblog import create_app; app = create_app(); print('OK')"

# Test feature flags
/d/fcc/uv-bin/uv run python -c "
from flaskblog import create_app
from flaskblog.features import is_feature_enabled
app = create_app()
with app.app_context():
    for k in ['translator', 'reader', 'faq', 'api']:
        print(f'{k}: {is_feature_enabled(k)}')
"

# Test toggle
/d/fcc/uv-bin/uv run python -c "
from flaskblog import create_app, db
from flaskblog.features import is_feature_enabled, set_flag
from flaskblog.models import User
app = create_app()
with app.app_context():
    admin = User.query.filter_by(username='Andriy').first()
    set_flag('translator', False, 'both', admin.id if admin else None)
    print(f'translator disabled: {not is_feature_enabled(\"translator\")}')
    set_flag('translator', None, 'both', admin.id if admin else None)
    print(f'translator reset: {is_feature_enabled(\"translator\")}')
"
```

---

## Notes for Review

1. **Shared DB assumption**: This works because both staging and production use the same Neon PostgreSQL database. If they ever use separate databases, the architecture would need adjustment.

2. **Cache TTL**: 60 seconds - changes take up to 60s to propagate. Can be reduced if needed.

3. **Security**: Dashboard only visible when `IS_STAGING=true` AND `is_admin()`. Even if someone guesses the URL on production, they get 403/404.

4. **Backward compatibility**: All flags default to config/env var values. No behavior change unless explicitly overridden.

5. **Audit trail**: Every change records `updated_by_id` and `date_updated`.