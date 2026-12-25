// Two sounds, both made here: a soft noise puff when a key goes down, a click when a tick lands. No game audio.
let ac = null;
let lastClick = 0;

export function wake() {
  ac ||= new (window.AudioContext || window.webkitAudioContext)();
  if (ac.state === "suspended") ac.resume();
}

export function puff() {
  if (!ac) return;
  const len = Math.floor(ac.sampleRate * 0.28);
  const buf = ac.createBuffer(1, len, ac.sampleRate);
  const d = buf.getChannelData(0);
  for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / len) ** 2;
  const src = ac.createBufferSource();
  src.buffer = buf;
  const low = ac.createBiquadFilter();
  low.type = "lowpass";
  low.frequency.value = 900;
  const gain = ac.createGain();
  gain.gain.value = 0.25;
  src.connect(low).connect(gain).connect(ac.destination);
  src.start();
}

export function click() {
  if (!ac || ac.currentTime - lastClick < 0.03) return;
  lastClick = ac.currentTime;
  const osc = ac.createOscillator();
  const gain = ac.createGain();
  osc.type = "square";
  osc.frequency.value = 1500;
  gain.gain.setValueAtTime(0.035, ac.currentTime);
  gain.gain.exponentialRampToValueAtTime(0.0001, ac.currentTime + 0.03);
  osc.connect(gain).connect(ac.destination);
  osc.start();
  osc.stop(ac.currentTime + 0.035);
}
