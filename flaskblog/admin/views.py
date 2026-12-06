"""Admin views for the feature flags dashboard."""

from flask import flash, redirect, request, url_for
from flask_admin import expose
from flask_admin.actions import action
from flask_admin.contrib.sqla import ModelView
from flask_admin.helpers import get_redirect_target
from markupsafe import Markup

from flaskblog import db
from flaskblog.features import DEFAULT_FLAGS, get_all_flags, invalidate_cache, set_flag
from flaskblog.models import FeatureFlag
from flaskblog.permissions import is_admin


class FeatureFlagView(ModelView):
    """Feature flags management - only visible on staging (IS_STAGING=true)."""

    # Only show on staging - checked in init_admin
    can_create = False
    can_delete = False
    can_edit = True
    can_view_details = True

    column_list = ['key', 'description', 'default_value', 'value', 'effective_value', 'environment', 'updated_by', 'date_updated']
    column_labels = {
        'key': 'Key',
        'description': 'Description',
        'default_value': 'Default',
        'value': 'Override',
        'effective_value': 'Effective',
        'environment': 'Environment',
        'updated_by': 'Updated By',
        'date_updated': 'Updated At',
    }
    column_descriptions = {
        'key': 'Internal feature flag key',
        'description': 'Human-readable description of what this flag controls',
        'default_value': 'Default from config/env var',
        'value': 'Override value (None = use default)',
        'effective_value': 'What actually applies (override or default)',
        'environment': 'Where this flag applies: staging, production, or both',
        'updated_by': 'Who last changed this flag',
        'date_updated': 'When this flag was last changed',
    }
    form_columns = ['value', 'environment']
    form_widget_args = {
        'value': {
            'description': 'True = enabled, False = disabled, Empty = use default',
        },
        'environment': {
            'description': 'Where this override applies',
        },
    }

    # Custom template for list view with toggle switches
    list_template = 'admin/feature_flag_list.html'
    base_template = 'admin/base.html'

    def is_accessible(self):
        return is_admin()

    def get_effective_value(self, context, model, name):
        """Display the effective value with a colored badge."""
        effective = model.effective_value
        if effective:
            return Markup('<span class="badge badge-success">Enabled</span>')
        return Markup('<span class="badge badge-danger">Disabled</span>')

    def get_value_display(self, context, model, name):
        """Display the override value with a colored badge."""
        if model.value is None:
            return Markup('<span class="text-muted">(default)</span>')
        if model.value:
            return Markup('<span class="badge badge-info">Enabled</span>')
        return Markup('<span class="badge badge-warning">Disabled</span>')

    def get_default_value_display(self, context, model, name):
        """Display the default value with a colored badge."""
        if model.default_value:
            return Markup('<span class="badge badge-light">True</span>')
        return Markup('<span class="badge badge-light">False</span>')

    # Custom column formatters
    column_formatters = {
        'default_value': get_default_value_display,
        'value': get_value_display,
        'effective_value': get_effective_value,
        'environment': lambda v, c, m, n: m.environment.capitalize(),
    }

    @action('enable', 'Enable Selected', 'Are you sure you want to enable selected flags?')
    def action_enable(self, ids):
        try:
            for id in ids:
                flag = db.session.get(FeatureFlag, id)
                if flag:
                    set_flag(flag.key, True, flag.environment)
            flash('Selected flags enabled.', 'success')
        except Exception as ex:
            flash(f'Failed to enable flags: {ex}', 'danger')

    @action('disable', 'Disable Selected', 'Are you sure you want to disable selected flags?')
    def action_disable(self, ids):
        try:
            for id in ids:
                flag = db.session.get(FeatureFlag, id)
                if flag:
                    set_flag(flag.key, False, flag.environment)
            flash('Selected flags disabled.', 'success')
        except Exception as ex:
            flash(f'Failed to disable flags: {ex}', 'danger')

    @action('reset', 'Reset to Default', 'Are you sure you want to reset selected flags to defaults?')
    def action_reset(self, ids):
        try:
            for id in ids:
                flag = db.session.get(FeatureFlag, id)
                if flag:
                    set_flag(flag.key, None, flag.environment)
            flash('Selected flags reset to defaults.', 'success')
        except Exception as ex:
            flash(f'Failed to reset flags: {ex}', 'danger')

    @expose('/toggle/<int:id>', methods=['POST'])
    def toggle(self, id):
        """AJAX endpoint to toggle a single flag."""
        flag = db.session.get(FeatureFlag, id)
        if flag is None:
            return {'success': False, 'error': 'Flag not found'}, 404

        new_value = not flag.effective_value
        try:
            set_flag(flag.key, new_value, flag.environment)
            # Re-fetch to get updated values
            flag = db.session.get(FeatureFlag, id)
            return {
                'success': True,
                'key': flag.key,
                'effective': flag.effective_value,
                'override': flag.value,
                'message': f"{flag.key} {'enabled' if new_value else 'disabled'}"
            }
        except Exception as ex:
            return {'success': False, 'error': str(ex)}, 500

    @expose('/reset/<int:id>', methods=['POST'])
    def reset(self, id):
        """AJAX endpoint to reset a single flag to default."""
        flag = db.session.get(FeatureFlag, id)
        if flag is None:
            return {'success': False, 'error': 'Flag not found'}, 404

        try:
            set_flag(flag.key, None, flag.environment)
            flag = db.session.get(FeatureFlag, id)
            return {
                'success': True,
                'key': flag.key,
                'effective': flag.effective_value,
                'override': flag.value,
                'message': f"{flag.key} reset to default"
            }
        except Exception as ex:
            return {'success': False, 'error': str(ex)}, 500

    @expose('/set_env/<int:id>', methods=['POST'])
    def set_env(self, id):
        """AJAX endpoint to change a flag's environment."""
        flag = db.session.get(FeatureFlag, id)
        if flag is None:
            return {'success': False, 'error': 'Flag not found'}, 404

        data = request.get_json() or {}
        new_env = data.get('environment')
        override_value = data.get('value')

        if new_env not in ('both', 'staging', 'production'):
            return {'success': False, 'error': 'Invalid environment'}, 400

        try:
            # If there's an override, preserve it with new environment
            if override_value is not None:
                set_flag(flag.key, override_value, new_env)
            else:
                # Just change environment, keep value as-is (None = default)
                flag.environment = new_env
                flag.date_updated = db.func.now()
                db.session.commit()
                invalidate_cache()

            flag = db.session.get(FeatureFlag, id)
            return {
                'success': True,
                'key': flag.key,
                'environment': flag.environment,
                'message': f"{flag.key} environment updated"
            }
        except Exception as ex:
            return {'success': False, 'error': str(ex)}, 500

    @expose('/get/<int:id>', methods=['GET'])
    def get_flag(self, id):
        """Get a single flag's current state."""
        flag = db.session.get(FeatureFlag, id)
        if flag is None:
            return {'success': False, 'error': 'Flag not found'}, 404

        return {
            'success': True,
            'key': flag.key,
            'effective': flag.effective_value,
            'override': flag.value,
            'environment': flag.environment,
            'updated_by': flag.updated_by.username if flag.updated_by else None,
            'date_updated': flag.date_updated.strftime('%Y-%m-%d %H:%M') if flag.date_updated else None
        }

    @expose('/bulk/<action>', methods=['POST'])
    def bulk_action(self, action):
        """Bulk enable/disable/reset for visible flags."""
        if action not in ('enable', 'disable', 'reset'):
            return {'success': False, 'error': 'Invalid action'}, 400

        data = request.get_json() or {}
        ids_str = data.get('ids', '')
        if not ids_str:
            return {'success': False, 'error': 'No flags specified'}, 400

        try:
            ids = [int(x) for x in ids_str.split(',') if x.strip()]
            count = 0
            for id in ids:
                flag = db.session.get(FeatureFlag, id)
                if not flag:
                    continue
                if action == 'enable':
                    set_flag(flag.key, True, flag.environment)
                elif action == 'disable':
                    set_flag(flag.key, False, flag.environment)
                elif action == 'reset':
                    set_flag(flag.key, None, flag.environment)
                count += 1

            return {
                'success': True,
                'message': f'{count} flag(s) {action}d',
                'count': count
            }
        except Exception as ex:
            return {'success': False, 'error': str(ex)}, 500