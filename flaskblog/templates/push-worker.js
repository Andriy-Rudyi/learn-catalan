/* The service worker of the reading reminders (flaskblog/reminders/push.py).
 * It only shows notifications: pages and files are never kept or served here.
 * The message that wakes it is empty; what to say is asked from the site, and
 * if the site does not answer (or nobody is logged in), it says the general thing. */
'use strict';
var SAID = {{ said | tojson }};

self.addEventListener('install', function () { self.skipWaiting(); });
self.addEventListener('activate', function (event) { event.waitUntil(self.clients.claim()); });

self.addEventListener('push', function (event) {
  event.waitUntil(
    fetch(SAID.message, { credentials: 'same-origin', cache: 'no-store' })
      .then(function (response) { return response.json(); })
      .catch(function () { return {}; })
      .then(function (told) {
        // Several when reminders of different languages came together; the tag
        // keeps the one shown twice to one.
        return Promise.all([told].concat(told.others || []).map(function (one) {
          return self.registration.showNotification(one.title || SAID.title, {
            body: one.body || SAID.body, icon: SAID.icon, tag: one.tag || 'reading', data: { url: one.url || SAID.url }
          });
        }));
      })
  );
});

self.addEventListener('notificationclick', function (event) {
  event.notification.close();
  event.waitUntil(self.clients.openWindow(event.notification.data.url));
});
