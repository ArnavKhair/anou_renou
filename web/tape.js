// Test mode: this window records itself, for the TV or for the room around it, whichever is the page of its own. Python
// says when, and gets a piece of the video every second. The microphone, the voice and the camera are recorded there, in tape.py.
"use strict";
const tape = (() => {
  const KINDS = ["video/x-matroska;codecs=avc1,opus", "video/x-matroska;codecs=avc1"];
  const post = (what, body = "") => fetch(`tape/${what}`, { method: "POST", body });
  let tried = 0, now = null;

  // Always the same size, whatever happens to the window: a video that changes size halfway can't be played everywhere
  function steady(stream, wide, high) {
    const video = document.createElement("video"), canvas = document.createElement("canvas"), g = canvas.getContext("2d", { alpha: false });
    canvas.width = wide; canvas.height = high; video.muted = true; video.srcObject = stream;
    const draw = () => {
      const w = video.videoWidth, h = video.videoHeight, k = Math.min(wide / w, high / h);
      g.fillStyle = getComputedStyle(root).backgroundColor; g.fillRect(0, 0, wide, high);
      g.drawImage(video, (wide - w * k) / 2, (high - h * k) / 2, w * k, h * k);
      video.requestVideoFrameCallback(draw);
    };
    video.requestVideoFrameCallback(draw);
    return video.play().then(() => canvas.captureStream(30));
  }

  async function begin(wide, high) {
    const sound = { suppressLocalAudioPlayback: false, echoCancellation: false, noiseSuppression: false, autoGainControl: false };
    const all = await navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 30, width: { ideal: wide }, height: { ideal: high } }, audio: sound, preferCurrentTab: true });
    try {
      const mimeType = KINDS.find(k => MediaRecorder.isTypeSupported(k));
      if (!mimeType) throw new Error("no H.264 video here");
      const picture = await steady(all, wide, high);
      const recorder = new MediaRecorder(new MediaStream([...picture.getVideoTracks(), ...all.getAudioTracks()]), { mimeType, videoBitsPerSecond: 4e6 });
      let line = Promise.resolve(true);            // one after the other, or the pieces get mixed up
      const next = (what, body) => { line = line.then(ok => ok && post(what, body).then(r => r.ok)).catch(() => false); return line; };
      const end = () => { if (recorder.state !== "inactive") recorder.stop(); };
      // It's refused if another window got there first
      let from = 0;
      recorder.onstart = () => next("begin", String(performance.now() - from)).then(ok => { if (!ok) end(); });
      recorder.ondataavailable = e => e.data.size && next("more", e.data);
      recorder.onstop = () => { next("end"); all.getTracks().forEach(t => t.stop()); now = null; };
      recorder.onerror = end;
      all.getVideoTracks()[0].onended = end;       // "Stop sharing" in Chrome's own bar
      from = performance.now(); recorder.start(1000);
      return end;
    } catch (e) { all.getTracks().forEach(t => t.stop()); throw e; }
  }

  // For every state that comes in. Not before everything has loaded: Chrome 159 crashes, more often than not, if a page
  // begins to record itself while the TV inside it is still loading
  return (s, wide, high) => {
    if (!s || document.readyState !== "complete") return;
    if (s.wanted && !s.on && !now && tried !== s.number) {
      tried = s.number;
      now = begin(wide, high).catch(e => { now = null; post("failed", `${e.name}: ${e.message}`).catch(() => {}); });
    } else if (!s.wanted && now) now.then(end => end && end());
  };
})();
