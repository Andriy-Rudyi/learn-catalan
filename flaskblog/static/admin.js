/* The admin panel (templates/admin/master.html): the theme button, the number
   of chosen rows, the quick search in a list that is all on the page, and a
   question before leaving a form with unsaved changes. */
(function () {
  var root = document.documentElement;
  var theme = document.querySelector('[data-admin-theme]');
  if (theme) {
    theme.addEventListener('click', function () {
      var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      try { localStorage.setItem('theme', next); } catch (error) {}
    });
  }

  var chosen = document.querySelector('[data-admin-selected]');
  if (chosen) {
    var button = chosen.querySelector('.dropdown-toggle');
    var label = button.textContent;
    var count = function () {
      var rows = document.querySelectorAll('.action-checkbox:checked').length;
      button.textContent = rows ? chosen.dataset.adminSelected.replace('{count}', rows) : label;
      button.classList.toggle('disabled', !rows);
      button.setAttribute('aria-disabled', !rows);
    };
    // After Flask-Admin's own script, which ticks every row at once.
    document.addEventListener('change', function () { setTimeout(count, 0); });
    window.addEventListener('pageshow', count);
    count();
  }

  document.querySelectorAll('[data-admin-find]').forEach(function (input) {
    input.addEventListener('input', function () {
      var wanted = input.value.trim().toLowerCase();
      document.querySelectorAll(input.dataset.adminFind).forEach(function (item) {
        item.hidden = item.textContent.toLowerCase().indexOf(wanted) === -1;
      });
    });
  });

  // The little window of a cell is placed before its field is there; moved
  // again, it does not stick out of the page. The second time is for the open
  // list of its field, which follows it.
  window.jQuery('[data-role^="x-editable"]').on('shown', function () {
    [0, 60].forEach(function (delay) {
      setTimeout(function () { window.dispatchEvent(new Event('resize')); }, delay);
    });
  });

  var form = document.querySelector('.admin-form');
  if (form) {
    var changed = false;
    // Select2 tells jQuery only.
    window.jQuery(form).on('input change', function () { changed = true; });
    form.addEventListener('submit', function () { changed = false; });
    window.addEventListener('beforeunload', function (event) {
      if (changed) { event.preventDefault(); event.returnValue = ''; }
    });
  }
})();
