/* The conjugator suggests infinitives as one types, in every language:
 * <input list="..." data-verbs="address that answers ?q= with {verbs: []}">. */
(function () {
  var input = document.querySelector('input[data-verbs]');
  var list = input && document.getElementById(input.getAttribute('list'));
  if (!input || !list) { return; }

  var timer = null;
  var controller = null;

  input.addEventListener('input', function () {
    var query = input.value.trim();
    window.clearTimeout(timer);
    if (query.length < 2) {
      list.innerHTML = '';
      return;
    }
    timer = window.setTimeout(function () {
      if (controller) { controller.abort(); }
      controller = new AbortController();
      fetch(input.getAttribute('data-verbs') + '?q=' + encodeURIComponent(query), { signal: controller.signal })
        .then(function (response) { return response.ok ? response.json() : { verbs: [] }; })
        .then(function (data) {
          list.innerHTML = '';
          (data.verbs || []).forEach(function (verb) {
            var option = document.createElement('option');
            option.value = verb;
            list.appendChild(option);
          });
        })
        .catch(function () { /* suggestions are optional */ });
    }, 150);
  });
})();
