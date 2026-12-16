// Jersey colours. Known IPL names get their franchise colour; any other
// team name gets a stable colour picked from the fallback list.
const KNOWN = {
    CSK: '#F5C518', MI: '#1573C9', RCB: '#D0202E', KKR: '#6B3FA0', SRH: '#F26A21',
    LSG: '#2BB5C9', GT: '#3A4F7A', DC: '#2F6FD6', PBKS: '#E4343F', RR: '#E75AA6',
};
const FALLBACK = ['#F5C518', '#1573C9', '#D0202E', '#6B3FA0', '#F26A21', '#2BB5C9', '#3FA66B', '#E75AA6', '#8C6B3F', '#5C7CFA'];

export const teamColor = (name = '') => {
    const key = name.trim().toUpperCase();
    if (KNOWN[key]) return KNOWN[key];
    let h = 0;
    for (let i = 0; i < key.length; i++) h = (h * 31 + key.charCodeAt(i)) >>> 0;
    return FALLBACK[h % FALLBACK.length];
};

// Pick black or white text for a jersey-coloured background
export const inkOn = (hex) => {
    const n = parseInt(hex.slice(1), 16);
    const [r, g, b] = [(n >> 16) & 255, (n >> 8) & 255, n & 255];
    return (0.299 * r + 0.587 * g + 0.114 * b) > 150 ? '#10241C' : '#FFFFFF';
};

export const formatPrice = (price) => {
    const n = Number(price) || 0;
    const fmt = (v) => String(parseFloat(v.toFixed(2)));
    if (n >= 10000000) return `₹${fmt(n / 10000000)} Cr`;
    if (n >= 100000) return `₹${fmt(n / 100000)} L`;
    return `₹${n}`;
};

// "50L", "1.5Cr" or a plain rupee number -> integer rupees, or null if invalid
export const parseAmount = (text) => {
    const t = String(text).trim();
    if (!/^\d+(\.\d+)?(L|Cr)?$/i.test(t)) return null;
    let n;
    if (/Cr$/i.test(t)) n = parseFloat(t) * 10000000;
    else if (/L$/i.test(t)) n = parseFloat(t) * 100000;
    else n = parseFloat(t);
    return Math.round(n);
};

export const postJSON = async (url, body) => {
    const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body || {}),
    });
    const data = await res.json().catch(() => ({}));
    return { ok: res.ok, data };
};
