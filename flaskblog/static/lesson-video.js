// A lesson's videos: the player comes from YouTube only when one is asked for.
// Without this script the link opens the video on YouTube itself.
(function () {
  document.addEventListener('click', function (event) {
    var link = event.target.closest && event.target.closest('a[data-video]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey) { return; }
    event.preventDefault();
    var title = link.querySelector('.lesson-video-title').textContent;
    var frame = document.createElement('iframe');
    frame.src = 'https://www.youtube-nocookie.com/embed/' + link.getAttribute('data-video') + '?autoplay=1&rel=0';
    frame.title = title;
    frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    frame.setAttribute('allowfullscreen', '');
    frame.setAttribute('referrerpolicy', 'strict-origin-when-cross-origin');
    var box = document.createElement('div');
    box.className = 'lesson-video-frame';
    box.appendChild(frame);
    // The link stays under the player, for a video that will not play here.
    link.removeAttribute('data-video');
    link.parentNode.insertBefore(box, link);
    frame.focus();
  });
})();
