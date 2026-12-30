const el = id => document.getElementById(id);
let stream, context, source, meter, recorder, recordingUrl;
let clipIntervals = 0, gaps = 0, silent = 0, clipStreak = 0, gapStreak = 0;
let lastVoice = 0, starting = false;

const db = value => Math.max(-60, 20 * Math.log10(Math.max(value, 0.000001)));
const displayDb = value => value <= -60 ? "−60 dBFS or less" : value.toFixed(1) + " dBFS";
function status(kind, title, advice) {
  if (el("status").textContent !== title) {
    el("status").className = "status " + kind;
    el("status").textContent = title;
    el("advice").textContent = advice;
  }
}
function update(data) {
  const rms = db(data.rms), peak = db(data.peak);
  el("rms").textContent = displayDb(rms);
  el("peak").textContent = displayDb(peak);
  const level = Math.max(-60, rms);
  el("bar").style.width = ((level + 60) / 60 * 100) + "%";
  el("meter").setAttribute("aria-valuenow", level.toFixed(0));
  const now = performance.now();
  if (rms > -38) lastVoice = now;
  silent = rms < -52 ? silent + 1 : 0;
  if (data.clips > 0) clipIntervals++;
  el("clips").textContent = clipIntervals;
  // A near-zero run amid recent activity may indicate a dropout or a natural pause.
  const possibleGap = data.zeroMs >= 35 && rms > -45 && now - lastVoice < 500;
  if (possibleGap && !gapStreak) gaps++;
  gapStreak = possibleGap ? 1 : 0;
  el("gaps").textContent = gaps;
  clipStreak = data.clips > 0 ? 3 : Math.max(0, clipStreak - 1);
  if (clipStreak) status("bad", "Clipping detected", "Lower microphone gain or move slightly farther away.");
  else if (silent >= 10) status("bad", "No clear input", "Speak into the mic. Check mute, input selection and system permissions.");
  else if (possibleGap) status("warn", "Possible audio gap", "Listen to a sample. Natural pauses can also trigger this indicator.");
  else if (rms < -38) status("warn", "Low input", "Speak normally and check microphone gain or distance.");
  else if (rms > -12) status("warn", "High input", "Consider lowering gain to leave room for louder speech.");
  else status("good", "Healthy input level", "Level looks usable. Listen to a sample to assess clarity and background noise.");
  el("bar").style.background = peak >= -0.1 ? "#ff8390" : rms < -38 ? "#e8bc61" : "#72d7bd";
}
async function devices() {
  const list = await navigator.mediaDevices.enumerateDevices();
  const selected = el("device").value;
  el("device").replaceChildren(new Option("System default", ""));
  for (const d of list.filter(d => d.kind === "audioinput" && d.deviceId && d.deviceId !== "default")) {
    el("device").add(new Option(d.label || "Microphone " + el("device").options.length, d.deviceId));
  }
  if ([...el("device").options].some(o => o.value === selected)) el("device").value = selected;
}
async function stop() {
  if (recorder && recorder.state !== "inactive") recorder.stop();
  if (stream) stream.getTracks().forEach(t => t.stop());
  if (source) source.disconnect();
  if (meter) meter.disconnect();
  if (context && context.state !== "closed") await context.close();
  stream = context = source = meter = null;
  el("start").disabled = false;
  el("stop").disabled = el("record").disabled = el("finish").disabled = true;
  el("device").disabled = false;
  el("bar").style.width = "0";
  el("meter").setAttribute("aria-valuenow", "-60");
  el("rms").textContent = el("peak").textContent = "—";
  status("idle", "Monitoring stopped", "Start monitoring to check the microphone again.");
}
el("start").onclick = async () => {
  if (starting) return;
  starting = true;
  el("start").disabled = true;
  el("error").textContent = "";
  try {
    const id = el("device").value;
    stream = await navigator.mediaDevices.getUserMedia({audio: {
      ...(id ? {deviceId: {exact: id}} : {}),
      echoCancellation: false, noiseSuppression: false, autoGainControl: false
    }});
    await devices();
    context = new AudioContext();
    await context.audioWorklet.addModule("meter-worklet.js");
    source = context.createMediaStreamSource(stream);
    meter = new AudioWorkletNode(context, "signal-meter");
    meter.port.onmessage = e => update(e.data);
    source.connect(meter);
    // Keep the graph active without playing the microphone through speakers.
    const mute = context.createGain();
    mute.gain.value = 0;
    meter.connect(mute).connect(context.destination);
    await context.resume();
    clipIntervals = gaps = silent = clipStreak = gapStreak = lastVoice = 0;
    el("clips").textContent = el("gaps").textContent = "0";
    el("stop").disabled = false;
    el("record").disabled = typeof MediaRecorder === "undefined";
    el("device").disabled = true;
    stream.getAudioTracks()[0].onended = () => {
      stop();
      el("error").textContent = "The microphone disconnected. Select an available input and restart.";
    };
  } catch (err) {
    await stop();
    el("error").textContent = "Could not access the microphone. Check browser and system permissions. " + err.message;
  } finally { starting = false; }
};
el("stop").onclick = stop;
el("record").onclick = () => {
  if (!stream) return;
  try {
    const chunks = [];
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
    recorder.onstop = () => {
      if (recordingUrl) URL.revokeObjectURL(recordingUrl);
      const blob = new Blob(chunks, {type: recorder.mimeType || "audio/webm"});
      recordingUrl = URL.createObjectURL(blob);
      el("playback").src = recordingUrl;
      el("playback").hidden = false;
      el("download").href = recordingUrl;
      el("download").download = "mic-sample." + (blob.type.includes("mp4") ? "m4a" : "webm");
      el("download").hidden = false;
      el("record").disabled = !stream;
      el("finish").disabled = true;
    };
    recorder.start();
    el("record").disabled = true;
    el("finish").disabled = false;
  } catch (err) { el("error").textContent = "Recording could not start: " + err.message; }
};
el("finish").onclick = () => {
  if (recorder && recorder.state !== "inactive") recorder.stop();
  el("finish").disabled = true;
};
navigator.mediaDevices?.addEventListener("devicechange", () => devices().catch(() => {}));
