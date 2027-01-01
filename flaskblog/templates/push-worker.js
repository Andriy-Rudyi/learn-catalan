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
        return self.registration.showNotification(told.title || SAID.title, {
          body: told.body || SAID.body, icon: SAID.icon, tag: 'reading', data: { url: told.url || SAID.url }
        });
      })
  );
});

self.addEventListener('notificationclick', function (event) {
  event.notification.close();
  event.waitUntil(self.clients.openWindow(event.notification.data.url));
});
