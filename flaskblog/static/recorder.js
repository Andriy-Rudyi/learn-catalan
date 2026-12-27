/* The learner's voice, recorded in the browser (MediaRecorder): used by the
 * monologue trainer (course-monologue.js) and "record yourself and compare"
 * (record-compare.js). The recording never leaves the device.
 *
 * voiceRecorder.start(onDone) asks for the microphone and resolves with a
 * MediaRecorder already running; its stop() releases the microphone and gives
 * onDone the recording (a Blob), or null when nothing was heard. It rejects
 * when there is no microphone or it is not allowed.
 */
window.voiceRecorder = {
  supported: !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder),

  start: function (onDone) {
    if (!window.voiceRecorder.supported) { return Promise.reject(new Error('no recorder')); }
    return navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
      var release = function () { stream.getTracks().forEach(function (track) { track.stop(); }); };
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
    });
  }
};
