/* The learner's voice, recorded in the browser (MediaRecorder): used by the
 * monologue trainer (course-monologue.js) and "record yourself and compare"
 * (record-compare.js). The recording never leaves the device.
 *
 * voiceRecorder.start(onDone) asks for the microphone and resolves with a
 * MediaRecorder already running; its stop() releases the microphone and gives
 * onDone the recording (a Blob), or null when nothing was heard. It rejects
 * when there is no microphone or it is not allowed.
 *
 * An iPhone switches its sound between playing and recording, and after
 * something was played a new recording could come out silent: so the page says
 * what it is going to do (navigator.audioSession, Safari only) and the
 * recording starts when the microphone is really heard (not "muted").
 */
window.voiceRecorder = {
  supported: !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder),

  // ms to wait for a microphone that is still silent
  WAIT: 2000,
  turn: 0,

  session: function (type) {
    try { if (navigator.audioSession) { navigator.audioSession.type = type; } } catch (error) { /* not needed there */ }
  },

  awake: function (stream) {
    var track = stream.getAudioTracks()[0];
    if (!track || !track.muted) { return Promise.resolve(stream); }
    return new Promise(function (resolve) {
      var ready = function () { resolve(stream); };
      track.addEventListener('unmute', ready, { once: true });
      window.setTimeout(ready, window.voiceRecorder.WAIT);
    });
  },

  start: function (onDone) {
    var voice = window.voiceRecorder;
    if (!voice.supported) { return Promise.reject(new Error('no recorder')); }
    voice.turn += 1;
    var mine = voice.turn;
    // Another recording may have begun before this one was put away: the sound
    // is then its own.
    var ended = function () { if (mine === voice.turn) { voice.session('auto'); } };
    voice.session('play-and-record');
    return navigator.mediaDevices.getUserMedia({ audio: true }).then(voice.awake).then(function (stream) {
      var release = function () {
        stream.getTracks().forEach(function (track) { track.stop(); });
        ended();   // or the sample would be played quietly, as in a call
      };
      var chunks = [];
      try {
        var recorder = new MediaRecorder(stream);
        recorder.ondataavailable = function (event) { if (event.data.size) { chunks.push(event.data); } };
        recorder.onstop = function () {
          release();
          onDone(chunks.length ? new Blob(chunks, { type: chunks[0].type || 'audio/webm' }) : null);
        };
        recorder.start();
        return recorder;
      } catch (error) {
        release();
        throw error;
      }
    }).catch(function (error) {
      ended();
      throw error;
    });
  }
};
