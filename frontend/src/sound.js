// Sale sounds, synthesised with Web Audio so there are no files to load.
// Browsers keep audio locked until the person taps or clicks once, so we
// unlock on the first interaction and stay quiet until then.
let ctx = null;
let muted = (() => { try { return localStorage.getItem('auction-muted') === '1'; } catch { return false; } })();

const getCtx = () => {
    if (!ctx) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return null;
        ctx = new AC();
    }
    return ctx;
};

export const unlockAudio = () => {
    const c = getCtx();
    if (c && c.state === 'suspended') c.resume();
};

if (typeof window !== 'undefined') {
    ['pointerdown', 'keydown', 'touchstart'].forEach((e) => window.addEventListener(e, unlockAudio, { passive: true }));
}

export const isMuted = () => muted;
export const setMuted = (v) => {
    muted = v;
    try { localStorage.setItem('auction-muted', v ? '1' : '0'); } catch { /* storage unavailable */ }
    if (!v) { unlockAudio(); knock(0, 0.5); } // short preview so people know it works
};

const noise = (c, secs) => {
    const buf = c.createBuffer(1, Math.max(1, Math.floor(c.sampleRate * secs)), c.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    return buf;
};

// One gavel knock: a woody click plus a low thump
function knock(at = 0, vol = 1) {
    const c = getCtx();
    if (!c || c.state !== 'running') return;
    const t = c.currentTime + at;

    const click = c.createBufferSource();
    click.buffer = noise(c, 0.08);
    const lp = c.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 2200;
    const cg = c.createGain();
    cg.gain.setValueAtTime(0.9 * vol, t); cg.gain.exponentialRampToValueAtTime(0.001, t + 0.07);
    click.connect(lp); lp.connect(cg); cg.connect(c.destination);
    click.start(t);

    const thump = c.createOscillator();
    thump.type = 'sine';
    thump.frequency.setValueAtTime(170, t); thump.frequency.exponentialRampToValueAtTime(48, t + 0.16);
    const tg = c.createGain();
    tg.gain.setValueAtTime(1.0 * vol, t); tg.gain.exponentialRampToValueAtTime(0.001, t + 0.22);
    thump.connect(tg); tg.connect(c.destination);
    thump.start(t); thump.stop(t + 0.25);
}

// Crowd swell plus a rising three-note chime, for the team that just bought
function cheer(at = 0.3) {
    const c = getCtx();
    if (!c || c.state !== 'running') return;
    const t = c.currentTime + at;

    const crowd = c.createBufferSource();
    crowd.buffer = noise(c, 1.4);
    const bp = c.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 1400; bp.Q.value = 0.7;
    const g = c.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(0.35, t + 0.35);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 1.4);
    crowd.connect(bp); bp.connect(g); g.connect(c.destination);
    crowd.start(t);

    [523.25, 659.25, 783.99].forEach((f, i) => {
        const o = c.createOscillator(); o.type = 'triangle'; o.frequency.value = f;
        const og = c.createGain();
        const s = t + i * 0.11;
        og.gain.setValueAtTime(0.0001, s);
        og.gain.exponentialRampToValueAtTime(0.28, s + 0.02);
        og.gain.exponentialRampToValueAtTime(0.0001, s + 0.5);
        o.connect(og); og.connect(c.destination);
        o.start(s); o.stop(s + 0.55);
    });
}

// Everyone hears the gavel; the buyer also gets the cheer and a phone buzz.
export function playSale(isBuyer) {
    if (isBuyer && navigator.vibrate) navigator.vibrate([140, 60, 140, 60, 320]);
    if (muted) return;
    knock(0);
    knock(0.17, 0.8);
    if (isBuyer) cheer(0.4);
}
