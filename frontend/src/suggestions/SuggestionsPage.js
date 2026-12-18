import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuction } from '../AuctionContext';
import useViewTeam from '../components/useViewTeam';
import { teamColor, inkOn, formatPrice } from '../theme';

const CR = 10000000;
const ACC = '#F2C14E', WARN = '#FF6B5B', GRID = 'rgba(234,244,228,.12)';
const BALANCE_ORDER = ['wicket_keeper', 'batsman', 'allrounder', 'bowler', 'uncapped', 'overseas'];
const DEMAND = { low: 'Low', medium: 'Medium', high: 'High' };
const RISK = { none: 'none', low: 'low', elevated: 'elevated', high: 'high' };
const CONF = { low: 'Low', medium: 'Medium', high: 'High' };

// Standard normal curve up to z (Abramowitz and Stegun 26.2.17)
const cdf = (z) => {
    const t = 1 / (1 + 0.2316419 * Math.abs(z));
    const d = 0.3989423 * Math.exp((-z * z) / 2);
    const p = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))));
    return z > 0 ? 1 - p : p;
};
const pct = (v) => `${Math.round(v * 100)}%`;
// Estimates are rough, so show them in sensible steps: nearest 1 L under 1 Cr, nearest 10 L above
const est$ = (v) => formatPrice(v >= CR ? Math.round(v / 1000000) * 1000000 : Math.round(v / 100000) * 100000);

// Where the final price is likely to land: a bell curve on a log scale, shaded between the 10th and 90th percentile.
const useNarrow = () => {
    const [narrow, setNarrow] = useState(window.innerWidth < 640);
    useEffect(() => {
        const on = () => setNarrow(window.innerWidth < 640);
        window.addEventListener('resize', on);
        return () => window.removeEventListener('resize', on);
    }, []);
    return narrow;
};

const PriceCurve = ({ est, bid, safe }) => {
    const narrow = useNarrow();
    const W = narrow ? 360 : 780, H = narrow ? 210 : 190, L = 10, R = 10, T = 16, B = 28;
    const base = est.base_price;
    const xmin = base * 0.8, xmax = Math.max(est.high * 1.4, base * 2);
    const x = (v) => L + ((W - L - R) * (v - xmin)) / (xmax - xmin);
    const m = Math.log(est.median), s = est.sd;
    const pdf = (v) => Math.exp(-((Math.log(v) - m) ** 2) / (2 * s * s)) / (v * s);
    const xs = Array.from({ length: 121 }, (_, i) => xmin + ((xmax - xmin) * i) / 120);
    const peak = Math.max(...xs.map(pdf));
    const y = (v) => T + (H - T - B) * (1 - pdf(v) / peak);
    const line = xs.map(v => `${x(v)},${y(v)}`).join(' ');
    const band = xs.filter(v => v >= est.low && v <= est.high);
    const area = band.length ? `M${x(band[0])},${H - B} ${band.map(v => `L${x(v)},${y(v)}`).join(' ')} L${x(band[band.length - 1])},${H - B} Z` : '';
    const span = (xmax - xmin) / CR;
    const step = [0.1, 0.25, 0.5, 1, 2, 5, 10, 20].find(k => span / k <= (narrow ? 4 : 8)) || 20;
    const ticks = [];
    for (let v = Math.ceil(xmin / CR / step) * step; v * CR <= xmax; v += step) ticks.push(+v.toFixed(2));
    const inView = (v) => v >= xmin && v <= xmax;
    return (
        <svg className="ch" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Where the final price is likely to land">
            {area && <path d={area} fill="rgba(242,193,78,.22)" />}
            <polyline points={line} fill="none" stroke={ACC} strokeWidth="2.5" />
            <line x1={L} x2={W - R} y1={H - B} y2={H - B} stroke={GRID} />
            {ticks.map(k => <text key={k} x={x(k * CR)} y={H - 10} textAnchor="middle">₹{k} Cr</text>)}
            <line x1={x(est.median)} x2={x(est.median)} y1={T} y2={H - B} stroke={ACC} strokeDasharray="3 3" />
            <text className="strong halo" x={x(est.median) + 5} y={T + 4}>likely {est$(est.median)}</text>
            {inView(bid) && <>
                <line x1={x(bid)} x2={x(bid)} y1={T} y2={H - B} stroke="#fff" strokeWidth="2" />
                <text className="strong halo" x={x(bid) - 5} y={T + 22} textAnchor="end">your bid {formatPrice(bid)}</text>
            </>}
            {safe > 0 && inView(safe) && <>
                <line x1={x(safe)} x2={x(safe)} y1={T} y2={H - B} stroke={WARN} strokeDasharray="2 3" />
                <text className="halo" x={x(safe) + 4} y={T + 40} style={{ fill: WARN }}>max bid</text>
            </>}
        </svg>
    );
};

const SuggestionsPage = () => {
    const { player, saleCount } = useAuction();
    const { user, isAdmin, viewTeam, teamParam, notFound } = useViewTeam('/suggestions');
    const [data, setData] = useState(null);
    const [error, setError] = useState(false);
    const [bid, setBid] = useState(null);
    const [sc, setSc] = useState(null);
    const stageId = player ? player.id : null;

    // Reload when the player on the stage changes and after every sale (the model learns from each one)
    useEffect(() => {
        if (!user || !viewTeam) return;
        let alive = true;
        fetch(`/api/suggestion/${encodeURIComponent(viewTeam)}`)
            .then(r => (r.ok ? r.json() : Promise.reject()))
            .then(d => { if (alive) { setData(d); setError(false); } })
            .catch(() => alive && setError(true));
        return () => { alive = false; };
    }, [user, viewTeam, stageId, saleCount]);

    const est = data && data.estimate;
    const playerId = data && data.player ? data.player.id : null;
    // A fresh test bid (the likely price, rounded to 10 L) for each new player
    useEffect(() => {
        if (est) setBid(Math.max(est.base_price, Math.round(est.median / 1000000) * 1000000));
    }, [playerId]); // eslint-disable-line react-hooks/exhaustive-deps

    // Private "if I win him at this price" check, asked of the server a moment after the slider stops
    useEffect(() => {
        if (!playerId || !bid || !viewTeam) { setSc(null); return undefined; }
        let alive = true;
        const t = setTimeout(() => {
            fetch(`/api/suggestion/${encodeURIComponent(viewTeam)}/scenario?bid=${bid}`)
                .then(r => (r.ok ? r.json() : Promise.reject()))
                .then(d => alive && setSc(d))
                .catch(() => alive && setSc(null));
        }, 200);
        return () => { alive = false; clearTimeout(t); };
    }, [playerId, bid, viewTeam, saleCount]);

    const chance = useMemo(() => (est && bid ? cdf((Math.log(bid / est.base_price) - est.mu) / est.sd) : null), [est, bid]);

    if (!user) return null;
    if (notFound) {
        return (
            <main className="page"><section className="panel">
                <h3>Team not found</h3>
                <p className="muted">There is no team called "{teamParam}".</p>
                <Link className="btn btn-ghost" to="/admin/dashboard">Back to dashboard</Link>
            </section></main>
        );
    }
    if (!viewTeam) return null;

    const color = teamColor(viewTeam);
    const back = `/auction/${encodeURIComponent(viewTeam)}`;
    const banner = (
        <section className="team-banner an-banner" style={{ '--team': color, '--ink': inkOn(color) }}>
            <div>
                <p className="banner-label">{isAdmin ? 'Buy suggestions (admin view)' : 'Buy suggestions'}</p>
                <h1 className="team-name">{viewTeam}</h1>
                <Link className="banner-back" to={back}>&larr; Back to the auction</Link>
            </div>
            <div>
                <p className="banner-label">Wallet left</p>
                <p className="wallet-amount money">{formatPrice(data ? data.wallet : 0)}</p>
            </div>
        </section>
    );
    if (error) return <main className="page">{banner}<section className="panel"><p className="muted">Could not load suggestions. Please refresh.</p></section></main>;
    if (!data) return <main className="page">{banner}<p className="muted">Loading suggestions&hellip;</p></main>;

    const { model, player: pl, verdict: v, similar, demand: dm } = data;
    const squad = BALANCE_ORDER.filter(k => data.squad[k]).map(k => ({ key: k, ...data.squad[k] }));
    const maxBid = est ? Math.max(est.base_price, Math.ceil((est.high * 1.5) / 1000000) * 1000000) : 0;

    const status = (
        <div className="an-card sg-model">
            <h3>Price model</h3>
            <p className="an-sub">Learns from every sale in this auction and retrains after each one.</p>
            <div className="sg-stats">
                <div><small>Sales learned</small><b>{model.sales}</b></div>
                <div><small>Confidence</small><span className={`sg-badge ${model.confidence}`}>{CONF[model.confidence]}</span></div>
                <div><small>Typical miss{model.miss_source === 'live record' ? ' (live)' : ''}</small><b>{model.typical_miss == null ? '–' : `±${pct(model.typical_miss)}`}</b></div>
                <div><small>Price spread (80%)</small><b>×{model.spread.toFixed(2)} / ÷{model.spread.toFixed(2)}</b></div>
            </div>
            {model.accuracy && (
                <p className="sg-acc">Live record: <b>{model.accuracy.n}</b> sales predicted before they happened. The actual price landed inside the range <b>{pct(model.accuracy.in_range)}</b> of the time, typically <b>{pct(model.accuracy.typical_miss)}</b> off
                    {model.accuracy.n >= 5 && Math.abs(model.accuracy.bias) >= 0.1 ? (model.accuracy.bias > 0 ? ', and the model has been running too high.' : ', and the model has been running too low.') : '.'}</p>
            )}
            {model.unusual_sales > 0 && <p className="an-note">{model.unusual_sales} unusual sale{model.unusual_sales === 1 ? '' : 's'} (far from the usual pattern) counted for less so one freak price does not skew the estimate.</p>}
            {model.sales < 20 && <p className="an-note">Early in the auction the estimate leans on typical premiums, so treat the range as rough. It sharpens as sales come in.</p>}
        </div>
    );

    if (!pl) {
        return (
            <main className="page an-page">
                {banner}
                <section className="panel"><h3>No player on the stage</h3><p className="muted">Suggestions appear here as soon as the next player comes up.</p></section>
                <div style={{ marginTop: '1rem' }}>{status}</div>
            </main>
        );
    }

    return (
        <main className="page an-page">
            {banner}
            <div className="sg-top">
                <div className="an-card sg-lot">
                    <p className="an-sub">On the stage now</p>
                    <h2 className="sg-name">{pl.name}</h2>
                    <p className="muted">{pl.category} &middot; {pl.type}</p>
                    <div className="sg-base"><span>Base price</span><b className="money">{formatPrice(pl.base_price)}</b></div>
                    <p className="an-note">{pl.pool_left} more {pl.category.toLowerCase()}{pl.pool_left === 1 ? '' : 's'} still to be auctioned</p>
                </div>

                <div className={`sg-verdict ${v.tone}`} aria-live="polite">
                    <span className="sg-label">{v.label}</span>
                    <h3>{v.title}{isAdmin ? '' : ` for ${viewTeam}`}</h3>
                    <ul className="sg-why">{v.reasons.map((r, i) => <li key={i} className={r.tone}>{r.text}</li>)}</ul>
                    <div className="sg-nums">
                        <div><small>Likely price (80% range)</small><b className="money">{est$(est.low)} – {est$(est.high)}</b></div>
                        <div><small>Recommended max bid</small><b className="money">{v.recommended_max_bid ? formatPrice(v.recommended_max_bid) : '–'}</b></div>
                        <div><small>Wallet after</small><b className="money">{v.wallet_after == null ? '–' : est$(v.wallet_after)}</b></div>
                    </div>
                    {v.hard_ceiling > 0 && v.label !== 'SKIP' && <p className="an-note">Squad-safe limit {formatPrice(v.hard_ceiling)}: the most you could pay and still afford the minimum players you must buy.</p>}
                </div>
            </div>

            {dm && (
                <div className="an-card sg-demand" style={{ marginTop: '.8rem' }}>
                    <div className="sg-dhead"><h3>Competition for this player</h3><span className={`sg-badge ${dm.level}`}>{DEMAND[dm.level]}</span></div>
                    <p className="an-sub">Counts only. Other teams' names and money stay private.</p>
                    <div className="sg-stats three">
                        <div><small>Other teams</small><b>{dm.others}</b></div>
                        <div><small>Can afford him</small><b>{dm.can_buy}</b></div>
                        <div><small>Still need this role</small><b>{dm.keen}</b></div>
                    </div>
                    <p className="sg-chance">{dm.text}</p>
                </div>
            )}

            <div className="an-card" style={{ marginTop: '.8rem' }}>
                <h3>How the price estimate is built</h3>
                <p className="an-sub">The typical premium over base price, adjusted for this player.</p>
                <div className="sg-chain">
                    {est.drivers.map((d, i) => (
                        <React.Fragment key={d.label}>
                            {i > 0 && <span className="arrow">&rarr;</span>}
                            <span className={i === 0 ? '' : d.factor > 1.005 ? 'up' : d.factor < 0.995 ? 'dn' : ''}>
                                {d.label}{i === 0 ? ` ${d.factor.toFixed(1)}×` : ` ×${d.factor.toFixed(2)}`}
                            </span>
                        </React.Fragment>
                    ))}
                    <span className="arrow">&rarr;</span><span className="eq">{est.premium.toFixed(1)}× base = {est$(est.median)}</span>
                </div>

                <h3 style={{ marginTop: '1rem' }}>Where the final price is likely to land</h3>
                <PriceCurve est={est} bid={bid || est.median} safe={v.recommended_max_bid} />
                <div className="sg-bid">
                    <label htmlFor="bidr">Test a bid</label>
                    <input id="bidr" type="range" min={est.base_price} max={maxBid} step="1000000" value={bid || est.median} onChange={(e) => setBid(+e.target.value)} />
                    <b className="money">{formatPrice(bid || 0)}</b>
                </div>
                {chance != null && (
                    <p className="sg-chance">Chance the final price stays at or under <b>{formatPrice(bid)}</b>: <b>{pct(chance)}</b></p>
                )}
                {sc && (
                    <div className="sg-scn">
                        <h4>If you win him at {formatPrice(sc.bid)}</h4>
                        {!sc.legal && <p className="sg-bad">Not allowed: {sc.error}</p>}
                        <div className="sg-stats three">
                            <div><small>Wallet after</small><b className="money">{formatPrice(sc.wallet_after)}</b></div>
                            <div><small>Slots left</small><b>{sc.slots_after}</b>{sc.slots_after > 0 && <em> {est$(sc.per_slot_after)} each</em>}</div>
                            <div><small>Share of wallet</small><b>{pct(sc.share_of_wallet)}</b></div>
                        </div>
                        <p className={`sg-risk ${sc.risk.level}`}><b>Overpayment risk: {RISK[sc.risk.level]}.</b> {sc.risk.text} ({sc.premium.toFixed(1)}× base){!sc.within_recommended && sc.legal ? ` Above your recommended max of ${formatPrice(sc.recommended_max_bid)}.` : ''}</p>
                        {sc.still_needed > 0 && <p className={sc.minimums_reachable ? 'an-note' : 'sg-bad'}>You would still need {sc.still_needed} more player{sc.still_needed === 1 ? '' : 's'} for your minimums{sc.minimums_reachable ? '.' : ', which this bid leaves you unable to afford or fit.'}</p>}
                        <div className="sg-squad">
                            {sc.after.map(r => (
                                <span key={r.label} className={r.short || r.over ? 'short' : ''}>{r.label} <b>{r.count}</b><em>{r.max == null ? `min ${r.min}` : r.min ? `${r.min}–${r.max}` : `max ${r.max}`}</em></span>
                            ))}
                        </div>
                    </div>
                )}
                <p className="an-note">This is the price a typical player like this fetches. It cannot see what other rooms will bid on the night.</p>
            </div>

            <div className="an-g2e" style={{ marginTop: '.8rem' }}>
                <div className="an-card">
                    <h3>Closest past sales</h3>
                    <p className="an-sub">Same role and type, nearest base price. Names and buyers are not shown.</p>
                    {similar.length === 0 ? <p className="muted">No comparable sale yet.</p> : (
                        <table className="an-table">
                            <thead><tr><th className="l">Role</th><th>Base</th><th>Paid</th><th>Premium</th></tr></thead>
                            <tbody>{similar.map((s, i) => (
                                <tr key={i}><td className="l">{s.role}, {s.type}</td><td>{formatPrice(s.base_price)}</td><td>{formatPrice(s.amount)}</td><td>{s.premium.toFixed(1)}×</td></tr>
                            ))}</tbody>
                        </table>
                    )}
                </div>
                {status}
            </div>

            <div className="an-card" style={{ marginTop: '.8rem' }}>
                <h3>Your squad against the rules</h3>
                <div className="sg-squad">
                    {squad.map(r => (
                        <span key={r.key} className={r.count < r.min ? 'short' : ''}>
                            {r.label} <b>{r.count}</b>
                            <em>{r.max == null ? `min ${r.min}` : r.min ? `${r.min}–${r.max}` : `max ${r.max}`}</em>
                        </span>
                    ))}
                    <span>Open slots <b>{data.open_slots}</b></span>
                </div>
            </div>
            <p className="an-note an-foot">Advice updates by itself when the next player comes up and after every sale. It is a guide, the decision is yours.</p>
        </main>
    );
};

export default SuggestionsPage;
