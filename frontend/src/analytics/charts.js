import React from 'react';
import { formatPrice } from '../theme';
import { CR, ROLES } from './compute';

// Colours picked to read on the dark green panels
const ACC = '#F2C14E';       // main series
const WARN = '#FF6B5B';      // below minimum / heavy premium
const DIM = '#A9C4B6';       // neutral, axis text
const GRID = 'rgba(234,244,228,.12)';
const BAND = 'rgba(242,193,78,.20)';
const cr = (v) => formatPrice(v);

// Round a max up to a tidy axis maximum and give its tick values
const nice = (max) => {
    if (max <= 0) return 1;
    const mag = Math.pow(10, Math.floor(Math.log10(max)));
    const f = max / mag;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * mag;
};
const ticks = (max, n) => {
    if (!n) { const mag = Math.pow(10, Math.floor(Math.log10(max))); n = Math.abs(max / mag - 2) < 1e-9 ? 4 : 5; }
    return Array.from({ length: n + 1 }, (_, i) => (max * i) / n);
};

const Svg = ({ w, h, label, children }) => (
    <svg className="ch" viewBox={`0 0 ${w} ${h}`} role="img" aria-label={label}>{children}</svg>
);

export const BurnDown = ({ a, d, bind }) => {
    const W = 640, H = 270, L = 56, R = 16, T = 14, B = 38;
    const slots = d.max_squad, start = a.start || 1;
    const x = (i) => L + (W - L - R) * i / slots;
    const y = (v) => T + (H - T - B) * (1 - v / start);
    const line = a.burn.map(p => `${x(p.i)},${y(p.left)}`).join(' ');
    const big = a.P.length ? a.P.reduce((m, p) => (p.amount > m.amount ? p : m)) : null;
    return (
        <Svg w={W} h={H} label="Purse remaining after each purchase, against an even spending pace">
            {ticks(start).map((v, i) => (
                <g key={i}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke={GRID} /><text x={L - 8} y={y(v) + 4} textAnchor="end">{cr(v)}</text></g>
            ))}
            {[0, 5, 10, 15, 20, 25].filter(i => i <= slots).map(i => <text key={i} x={x(i)} y={H - 20} textAnchor="middle">{i}</text>)}
            <text x={(L + W - R) / 2} y={H - 5} textAnchor="middle">players bought</text>
            <line x1={x(0)} y1={y(start)} x2={x(slots)} y2={y(0)} stroke={DIM} strokeDasharray="5 4" strokeWidth="1.5" />
            <polyline points={line} fill="none" stroke={ACC} strokeWidth="2.5" strokeLinejoin="round" />
            {a.n > 0 && a.n < slots && (
                <line x1={x(a.n)} y1={y(a.left)} x2={x(slots)} y2={y(0)} stroke={ACC} strokeWidth="2" strokeDasharray="2 4" />
            )}
            {a.burn.slice(1).map(p => (
                <g key={p.i}>
                    <circle cx={x(p.i)} cy={y(p.left)} r="4" fill={ACC} stroke="#17463A" strokeWidth="2" />
                    <circle cx={x(p.i)} cy={y(p.left)} r="11" fill="transparent" {...bind(<><b>#{p.p.order} {p.p.player_name}</b><br />Paid {cr(p.p.amount)}<br />Purse left {cr(p.left)}</>)} />
                </g>
            ))}
            {big && (() => {
                const pt = a.burn[big.order];
                return <text className="strong halo" x={x(pt.i) + 9} y={y(pt.left) - 8}>#{big.order} {big.player_name} {cr(big.amount)}</text>;
            })()}
        </Svg>
    );
};

export const RulesTracker = ({ a, d, bind }) => {
    const rows = [
        ...ROLES.map(([k, label]) => ({ label, count: a.roleCount[k], min: d.rules[k].min, max: d.rules[k].max })),
        { label: 'Overseas', count: a.overseas, min: 0, max: d.rules.overseas.max },
        { label: 'Uncapped', count: a.uncapped, min: d.rules.uncapped.min, max: null },
    ];
    const MAXV = Math.max(12, ...rows.map(r => Math.max(r.count, r.max ?? r.min) + 1));
    const W = 640, L = 118, R = 150, rowH = 31;
    const x = (v) => L + (W - L - R) * v / MAXV;
    return (
        <>
            <Svg w={W} h={14 + rows.length * rowH + 8} label="Players held in each role against the allowed range">
                {rows.map((r, i) => {
                    const y = 14 + i * rowH, below = r.count < r.min, above = r.max != null && r.count > r.max;
                    const range = `Held ${r.count}, allowed ${r.min} to ${r.max ?? 'no limit'}`;
                    return (
                        <g key={r.label}>
                            <text className="strong" x={L - 10} y={y + 13} textAnchor="end">{r.label}</text>
                            <rect x={L} y={y} width={W - L - R} height="18" rx="3" fill="rgba(234,244,228,.06)" />
                            <rect x={x(r.min)} y={y} width={x(Math.min(r.max ?? MAXV, MAXV)) - x(r.min)} height="18" fill={BAND} {...bind(<><b>{r.label}</b><br />{range}</>)} />
                            <rect x={L} y={y + 4} width={Math.max(2, x(r.count) - L)} height="10" rx="2" fill={below || above ? WARN : ACC} {...bind(<><b>{r.label}</b><br />{range}</>)} />
                            <text className="strong" x={W - R + 8} y={y + 13}>{r.count}{below ? `  (needs ${r.min - r.count} more)` : above ? '  (over the limit)' : ''}</text>
                        </g>
                    );
                })}
            </Svg>
            <div className="an-legend">
                <span><i style={{ background: ACC }} />Held, within rules</span>
                <span><i style={{ background: WARN }} />Held, below minimum</span>
                <span><i style={{ background: BAND }} />Allowed range</span>
            </div>
        </>
    );
};

export const Histogram = ({ a, bind }) => {
    const W = 400, H = 230, L = 30, B = 34, T = 10;
    const top = Math.max(2, ...a.bins.map(b => b.count));
    const step = top <= 6 ? 1 : top <= 12 ? 2 : 5;
    const mx = Math.ceil((top + 1) / step) * step;
    const bw = (W - L - 10) / a.bins.length;
    return (
        <Svg w={W} h={H} label="Number of players in each price band">
            {ticks(mx, mx / step).map((v, i) => { const yy = T + (H - T - B) * (1 - v / mx); return <g key={i}><line x1={L} x2={W - 10} y1={yy} y2={yy} stroke={GRID} /><text x={L - 6} y={yy + 4} textAnchor="end">{Math.round(v)}</text></g>; })}
            {a.bins.map((b, i) => {
                const h = (H - T - B) * b.count / mx, xx = L + i * bw + 4, yy = H - B - h;
                return (
                    <g key={b.label}>
                        <rect x={xx} y={yy} width={bw - 8} height={Math.max(h, 0)} rx="3" fill={ACC} {...bind(<><b>₹{b.label} Cr</b><br />{b.count} player{b.count === 1 ? '' : 's'}</>)} />
                        <text className="strong" x={xx + (bw - 8) / 2} y={yy - 5} textAnchor="middle">{b.count}</text>
                        <text x={xx + (bw - 8) / 2} y={H - 18} textAnchor="middle">{b.label}</text>
                    </g>
                );
            })}
            <text x={W - 10} y={H - 2} textAnchor="end">price paid, ₹ Cr</text>
        </Svg>
    );
};

export const Scatter = ({ a, bind }) => {
    const W = 400, H = 230, L = 36, B = 32, T = 10, R = 14;
    const xmax = nice(Math.max(1, ...a.P.map(p => p.base_price / CR)) * 1.1);
    const ymax = nice(Math.max(1, ...a.P.map(p => p.amount / CR)) * 1.1);
    const x = (v) => L + (W - L - R) * v / xmax, y = (v) => T + (H - T - B) * (1 - v / ymax);
    return (
        <Svg w={W} h={H} label="Base price against price paid for each player">
            {ticks(ymax).map((v, i) => <g key={i}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke={GRID} /><text x={L - 6} y={y(v) + 4} textAnchor="end">{+v.toFixed(1)}</text></g>)}
            {ticks(xmax).map((v, i) => <text key={i} x={x(v)} y={H - 16} textAnchor="middle">{+v.toFixed(2)}</text>)}
            {[[1, DIM], [5, WARN]].map(([m, c]) => {
                const xe = Math.min(xmax, ymax / m);
                return <g key={m}><line x1={x(0)} y1={y(0)} x2={x(xe)} y2={y(xe * m)} stroke={c} strokeDasharray="4 3" /><text className="halo" x={x(xe) - 4} y={y(xe * m) + (m === 1 ? -5 : 13)} textAnchor="end" fill={c} style={{ fill: c }}>{m}×</text></g>;
            })}
            {a.P.map(p => (
                <circle key={p.order} cx={x(p.base_price / CR)} cy={y(p.amount / CR)} r={p.overseas ? 6 : 5}
                    fill={p.overseas ? '#17463A' : ACC} stroke={ACC} strokeWidth="2"
                    {...bind(<><b>{p.player_name}</b><br />Base {cr(p.base_price)} → Paid {cr(p.amount)}<br />{p.x.toFixed(1)}× base</>)} />
            ))}
            <text x={W - R} y={H - 2} textAnchor="end">base ₹ Cr (across) · paid ₹ Cr (up)</text>
        </Svg>
    );
};

export const PremiumBars = ({ a, d, bind }) => {
    const W = 400, H = 230, L = 32, B = 34, T = 10;
    const la = d.league ? d.league.metrics.premium.league_avg : null;
    const mx = nice(Math.max(2, la || 0, ...a.P.map(p => p.x)) * 1.1);
    const y = (v) => T + (H - T - B) * (1 - v / mx);
    const bw = (W - L - 8) / Math.max(a.P.length, 1);
    return (
        <Svg w={W} h={H} label="Price paid divided by base price for each purchase, in order">
            {ticks(mx).map((v, i) => <g key={i}><line x1={L} x2={W - 8} y1={y(v)} y2={y(v)} stroke={GRID} /><text x={L - 6} y={y(v) + 4} textAnchor="end">{+v.toFixed(1)}×</text></g>)}
            {a.P.map((p, i) => {
                const xx = L + i * bw + 2;
                return (
                    <g key={p.order}>
                        <rect x={xx} y={y(p.x)} width={Math.max(bw - 4, 2)} height={H - B - y(p.x)} rx="2" fill={p.x > 5 ? WARN : ACC} {...bind(<><b>#{p.order} {p.player_name}</b><br />{p.x.toFixed(1)}× base ({cr(p.base_price)} → {cr(p.amount)})</>)} />
                        {a.P.length <= 25 && <text x={xx + (bw - 4) / 2} y={H - 18} textAnchor="middle">{p.order}</text>}
                    </g>
                );
            })}
            {la != null && <><line x1={L} x2={W - 8} y1={y(la)} y2={y(la)} stroke="#EAF4E4" strokeDasharray="4 3" /></>}
            <text x={W - 8} y={H - 2} textAnchor="end">purchase order</text>
        </Svg>
    );
};
