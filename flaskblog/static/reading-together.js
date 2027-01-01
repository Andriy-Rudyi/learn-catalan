/* The link to read a book together: copy it, or hand it to the device's own
 * "share" (partials/reading_together.html). Without either it is there to select. */
(function () {
  'use strict';
  var link = document.getElementById('together-link');
  var copy = document.getElementById('together-copy');
  var share = document.getElementById('together-share');
  if (!link) { return; }
  link.addEventListener('focus', function () { link.select(); });
  if (navigator.clipboard && navigator.clipboard.writeText) {
    var label = copy.textContent;
    copy.hidden = false;
    copy.addEventListener('click', function () {
      navigator.clipboard.writeText(link.value).then(function () {
        copy.textContent = copy.getAttribute('data-done');
        window.setTimeout(function () { copy.textContent = label; }, 2000);
      }, function () { link.focus(); });
    });
  }
  if (navigator.share) {
    share.hidden = false;
    share.addEventListener('click', function () {
      navigator.share({ url: link.value }).catch(function () { /* closed without sending */ });
    });
  }
})();
