# Admin Dashboard with Feature Flags - Implementation Plan

## Goal
Create an Admin Dashboard that:
1. **Only visible on test/staging** (laptop server running `dev` branch)
2. **Controls features for production** via feature flags stored in database
3. Example: Disable translator for all users with one button click

## Architecture

### Environment Detection
- Test/staging (laptop): `IS_STAGING=true` environment variable
- Production: no `IS_STAGING` or `IS_STAGING=false`
- Dashboard only accessible when `IS_STAGING=true` AND user is admin

### Feature Flag System
- New `FeatureFlag` model in database
- Flags: `translator_enabled`, `reader_enabled`, `reading_enabled`, `course_c1_enabled`, `phonetics_trainer_enabled`, `transcription_enabled`, `dacco_enabled`, `apertium_words_enabled`, `senses_enabled`, `seo_enabled`, `faq_enabled`, `api_enabled`, etc.
- Each flag: key, description, default value, current value, environment (staging/prod/both)
- Stored in shared Neon database → both test and prod read same flags

### Admin Dashboard (Flask-Admin)
- New `FeatureFlagView` in Flask-Admin
- Only registered when `IS_STAGING=true`
- Shows all flags with toggle switches
- Real-time effect (no deploy needed)

### Route Integration
- Replace `current_app.config.get('TRANSLATOR', True)` with `is_feature_enabled('translator')`
- `is_feature_enabled(key)` checks DB flag, falls back to config env var
- Cached for performance (simple in-memory cache with TTL)

## Implementation Steps

### 1. Add FeatureFlag Model & Migration
- `flaskblog/models.py`: new `FeatureFlag` model
- Migration: `flask db migrate -m "Add feature flags"`

### 2. Add Feature Flag Service
- `flaskblog/features.py`: `is_feature_enabled(key)`, `get_all_flags()`, `set_flag(key, value, env)`
- Simple in-memory cache (TTL 60s)

### 3. Create Admin Dashboard View
- `flaskblog/admin/routes.py`: `FeatureFlagView` with custom template
- Register only when `IS_STAGING=true`
- Custom template with toggle switches, descriptions

### 4. Update Config to Use Feature Flags
- `flaskblog/config.py`: Add `IS_STAGING = os.getenv('IS_STAGING', 'False') == 'True'`
- Keep existing env vars as defaults for flags

### 5. Update Routes to Check Feature Flags
- `flaskblog/translator/routes.py`: `@translator.before_request` → `is_feature_enabled('translator')`
- Same for: reader, reading, course, phonetics, transcription, dacco, apertium, senses, seo, faq, api

### 6. Add Feature Flag Initialization
- On app startup: ensure default flags exist in DB
- `flaskblog/__init__.py`: call `init_feature_flags(app)`

### 7. Template & UI
- `flaskblog/templates/admin/feature_flag_list.html`: Custom list view with toggles
- AJAX for instant updates without page reload

## Database Schema

```sql
CREATE TABLE feature_flag (
    id INTEGER PRIMARY KEY,
    key VARCHAR(50) UNIQUE NOT NULL,      -- 'translator', 'reader', etc.
    description TEXT,                      -- Human-readable description
    default_value BOOLEAN NOT NULL,        -- Default from config/env
    value BOOLEAN NOT NULL,                -- Current overridden value
    environment VARCHAR(20) NOT NULL,      -- 'staging', 'production', 'both'
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_by INTEGER REFERENCES user(id)
);
```

## Default Flags (from current config.py)

| Key | Description | Default | Env Var |
|-----|-------------|---------|---------|
| `translator` | Перекладач (/translator) | True | TRANSLATOR |
| `reader` | Тексти (/text) | True | READER |
| `reading` | Читання (/reading) | True | READING |
| `course_c1` | Курс C1 (/c1) | True | COURSE_C1 |
| `phonetics_trainer` | Тренер фонетики | True | PHONETICS_TRAINER |
| `transcription` | Транскрипція слів | True | TRANSCRIPTION |
| `dacco` | Словник DACCO | True | DACCO |
| `apertium_words` | Слова з Apertium | True | APERTIUM_WORDS |
| `senses` | Значення слів (SENSES) | True | SENSES |
| `seo` | SEO / sitemap | True | SEO |
| `faq` | FAQ сторінка | True | SHOW_FAQ |
| `api` | Відкрите API | True | API_RATE_LIMIT > 0 |

## Security
- Dashboard only accessible when: `IS_STAGING=true` AND `is_admin()`
- Feature flag changes logged (who, when, what)
- Production can't access dashboard even if admin

## Testing
- Unit tests for `is_feature_enabled()`
- Integration test: toggle flag → verify route returns 404/200
- Test cache invalidation

## Deployment
1. Add `IS_STAGING=true` to laptop server env
2. Deploy migration to prod (flags table created)
3. Deploy code to both
4. On laptop: access `/admin/featureflag/` to manage flags
5. Changes apply instantly to both staging and prod (same DB)

## Rollback
- Any flag can be toggled back instantly
- No deploy needed for rollback