import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuction } from '../AuctionContext';
import useViewTeam from '../components/useViewTeam';
import { teamColor, inkOn, formatPrice } from '../theme';
import { buildAnalytics, buildInsights } from './compute';
import { BurnDown, RulesTracker, Histogram, Scatter, PremiumBars } from './charts';

const pillClass = (x) => (x > 5 ? 'bad' : x > 3 ? 'warn' : 'ok');

const AnalyticsPage = () => {
    const { wallets, saleCount } = useAuction();
    const { user, isAdmin, viewTeam, teamParam, notFound } = useViewTeam('/analytics');
    const [data, setData] = useState(null);
    const [error, setError] = useState(false);
    const [tip, setTip] = useState(null);

    // Reload after every sale so the numbers stay current
    useEffect(() => {
        if (!user || !viewTeam) return;
        let alive = true;
        fetch(`/api/analytics/${encodeURIComponent(viewTeam)}`)
            .then(r => (r.ok ? r.json() : Promise.reject()))
            .then(d => { if (alive) { setData(d); setError(false); } })
            .catch(() => alive && setError(true));
        return () => { alive = false; };
    }, [user, viewTeam, saleCount]);

    const a = useMemo(() => (data ? buildAnalytics(data) : null), [data]);
    const insights = useMemo(() => (data && a ? buildInsights(a, data) : []), [data, a]);

    if (!user) return null;
    if (notFound) {
        return (
            <main className="page">
                <section className="panel">
                    <h3>Team not found</h3>
                    <p className="muted">There is no team called "{teamParam}".</p>
                    <Link className="btn btn-ghost" to="/admin/dashboard">Back to dashboard</Link>
                </section>
            </main>
        );
    }
    if (!viewTeam) return null;

    const color = teamColor(viewTeam);
    const back = `/auction/${encodeURIComponent(viewTeam)}`;
    const wallet = wallets[viewTeam] ?? (data ? data.wallet : 0);
    const bind = (node) => ({
        onMouseMove: (e) => setTip({ x: e.clientX, y: e.clientY, node }),
        onMouseLeave: () => setTip(null),
    });

    const banner = (
        <section className="team-banner an-banner" style={{ '--team': color, '--ink': inkOn(color) }}>
            <div>
                <p className="banner-label">{isAdmin ? 'Team analytics (admin view)' : 'Team analytics'}</p>
                <h1 className="team-name">{viewTeam}</h1>
                <Link className="banner-back" to={back}>&larr; Back to the auction</Link>
            </div>
            <div>
                <p className="banner-label">Wallet left</p>
                <p className="wallet-amount money">{formatPrice(wallet)}</p>
            </div>
        </section>
    );

    if (error) return <main className="page">{banner}<section className="panel"><p className="muted">Could not load analytics. Please refresh.</p></section></main>;
    if (!a) return <main className="page">{banner}<p className="muted">Loading analytics&hellip;</p></main>;
    if (a.n === 0) {
        return (
            <main className="page">{banner}
                <section className="panel"><h3>No purchases yet</h3><p className="muted">Your analytics appear here after your first buy, and update after every sale.</p></section>
            </main>
        );
    }

    const kpis = [
        ['Total spent', formatPrice(a.spent), `${Math.round(a.spent / a.start * 100)}% of purse used`, ''],
        ['Players bought', `${a.n} / ${data.max_squad}`, `${a.open} slot${a.open === 1 ? '' : 's'} open`, ''],
        ['Avg price per player', formatPrice(a.avg), data.league ? `Other teams avg ${formatPrice(data.league.metrics.avg_price.league_avg)}` : 'No comparison yet', ''],
        ['Wallet per open slot', a.open ? formatPrice(a.plan.perSlot) : '–', `Even pace ${formatPrice(a.plan.evenPace)}`, a.open && a.plan.perSlot < a.plan.evenPace * 0.6 ? 'bad' : ''],
        ['Avg premium on base', `${a.prem.toFixed(1)}×`, data.league ? `Other teams avg ${data.league.metrics.premium.league_avg.toFixed(1)}×` : 'No comparison yet', ''],
        ['Top-2 concentration', `${Math.round(a.concentration * 100)}%`, a.top2.length === 2 ? `${a.top2[0].player_name} + ${a.top2[1].player_name}` : '', a.concentration > 0.35 ? 'warn' : ''],
    ];
    const plan = [
        ['Purse remaining', formatPrice(a.plan.left)],
        ['Open squad slots', a.plan.open],
        ['Players still needed for minimums', `${a.plan.slotsNeeded}`],
        ['Reserve for those at ₹0.2 Cr each', formatPrice(a.plan.reserve)],
        ['Free spending room', formatPrice(a.plan.freeRoom)],
        ['Max safe single bid', formatPrice(a.plan.maxSafeBid)],
        ['Average per open slot', a.open ? formatPrice(a.plan.perSlot) : '–'],
    ];
    const lg = data.league;
    const leagueRows = lg ? [
        ['Total spent', 'spent', formatPrice], ['Players bought', 'players', (v) => Math.round(v)],
        ['Average price', 'avg_price', formatPrice], ['Average premium', 'premium', (v) => `${v.toFixed(1)}×`],
    ] : [];
    const ov = a.P.filter(p => p.overseas), un = a.P.filter(p => p.uncapped);
    const sumAmt = (arr) => arr.reduce((s, p) => s + p.amount, 0);

    return (
        <main className="page an-page">
            {banner}

            <h2 className="an-h">1 · Headline metrics</h2>
            <div className="an-kpis">
                {kpis.map(([t, v, s, tone]) => (
                    <div className="an-card an-kpi" key={t}><p>{t}</p><b className="money">{v}</b><em className={tone}>{s}</em></div>
                ))}
            </div>

            <h2 className="an-h">2 · Spend pacing and purse planning</h2>
            <div className="an-g2">
                <div className="an-card"><h3>Purse burn-down vs even pacing</h3>
                    <p className="an-sub">Purse remaining after each purchase. The grey dashed line is the purse left if the whole purse were spread evenly over {data.max_squad} slots. Below it means you front-loaded your spending.</p>
                    <BurnDown a={a} d={data} bind={bind} />
                    <div className="an-legend">
                        <span><i className="ln solid" />Purse left after each buy</span>
                        <span><i className="ln dash" />Even pace</span>
                        {a.open > 0 && <span><i className="ln dot" />{a.open} open slots at {formatPrice(a.plan.perSlot)} each</span>}
                    </div></div>
                <div className="an-card"><h3>Purse planning</h3><p className="an-sub">What the remaining wallet has to cover</p>
                    <table className="an-table"><tbody>{plan.map(([k, v]) => <tr key={k}><td className="l">{k}</td><td><b>{v}</b></td></tr>)}</tbody></table></div>
            </div>

            <h2 className="an-h">3 · Composition and rule compliance</h2>
            <div className="an-g2">
                <div className="an-card"><h3>Squad rules tracker</h3><p className="an-sub">Bar = players held. Shaded band = allowed range.</p>
                    <RulesTracker a={a} d={data} bind={bind} /></div>
                <div className="an-card"><h3>Spend by role</h3><p className="an-sub">Total, count and average price</p>
                    <table className="an-table">
                        <thead><tr><th className="l">Role</th><th>Players</th><th>Spent</th><th>Avg</th><th>Share</th></tr></thead>
                        <tbody>{a.byRole.map(r => (
                            <tr key={r.key}><td className="l">{r.label}</td><td>{r.count}</td><td>{formatPrice(r.spent)}</td><td>{r.count ? formatPrice(r.avg) : '–'}</td>
                                <td className="an-share"><span><i style={{ width: `${r.share * 100}%` }} /></span>{Math.round(r.share * 100)}%</td></tr>
                        ))}</tbody>
                    </table>
                    <p className="an-note">Overseas: {ov.length} player{ov.length === 1 ? '' : 's'}, {formatPrice(sumAmt(ov))} ({Math.round(sumAmt(ov) / a.spent * 100)}%) · Uncapped: {un.length} player{un.length === 1 ? '' : 's'}, {formatPrice(sumAmt(un))} ({Math.round(sumAmt(un) / a.spent * 100)}%)</p>
                </div>
            </div>

            <h2 className="an-h">4 · Price behaviour</h2>
            <div className="an-g3">
                <div className="an-card"><h3>Price distribution</h3><p className="an-sub">Players in each price band</p><Histogram a={a} bind={bind} /></div>
                <div className="an-card"><h3>Base price vs price paid</h3><p className="an-sub">Hollow dot = overseas. Above the 5× line = heavy premium.</p><Scatter a={a} bind={bind} /></div>
                <div className="an-card"><h3>Premium over base, per buy</h3><p className="an-sub">Price paid ÷ base price, in purchase order. Red = above 5×.</p><PremiumBars a={a} d={data} bind={bind} />
                    {data.league && <div className="an-legend"><span><i className="ln dash light" />Other teams avg {data.league.metrics.premium.league_avg.toFixed(1)}×</span></div>}</div>
            </div>

            <h2 className="an-h">5 · How you compare</h2>
            <div className="an-g2e">
                <div className="an-card"><h3>Against the other teams</h3>
                    {lg ? (<>
                        <p className="an-sub">Rank is out of {lg.teams} teams (1 = highest). Other teams' names and figures are not shown.</p>
                        <table className="an-table">
                            <thead><tr><th className="l">Metric</th><th>You</th><th>Other teams avg</th><th>Your rank</th></tr></thead>
                            <tbody>{leagueRows.map(([label, key, fmt]) => (
                                <tr key={key}><td className="l">{label}</td><td><b>{fmt(lg.metrics[key].you)}</b></td><td>{fmt(lg.metrics[key].league_avg)}</td><td>#{lg.metrics[key].rank}</td></tr>
                            ))}</tbody>
                        </table></>
                    ) : <p className="an-sub">The comparison appears once other teams are in the auction.</p>}
                </div>
                <div className="an-card"><h3>Key insights</h3><p className="an-sub">Written from the numbers on this page</p>
                    <ul className="an-ins">{insights.map((i, k) => <li key={k} className={i.warn ? 'w' : ''}>{i.text}</li>)}</ul></div>
            </div>

            <h2 className="an-h">6 · Purchase ledger</h2>
            <div className="an-card an-scroll">
                <table className="an-table an-ledger">
                    <thead><tr><th className="l">#</th><th className="l">Player</th><th className="l">Role</th><th className="l">Type</th><th>Base</th><th>Paid</th><th>Premium</th><th>% of spend</th><th>Purse left</th></tr></thead>
                    <tbody>
                        {a.P.map((p, i) => (
                            <tr key={p.order}><td className="l">{p.order}</td><td className="l"><b>{p.player_name}</b></td><td className="l">{p.category}</td><td className="l">{p.type}</td>
                                <td>{formatPrice(p.base_price)}</td><td>{formatPrice(p.amount)}</td>
                                <td><span className={`an-pill ${pillClass(p.x)}`}>{p.x.toFixed(1)}×</span></td>
                                <td>{(p.amount / a.spent * 100).toFixed(1)}%</td><td>{formatPrice(a.burn[i + 1].left)}</td></tr>
                        ))}
                        <tr className="an-total"><td className="l" colSpan="4">Total</td><td>{formatPrice(a.P.reduce((s, p) => s + p.base_price, 0))}</td><td>{formatPrice(a.spent)}</td><td>{a.prem.toFixed(1)}×</td><td>100%</td><td>{formatPrice(a.left)}</td></tr>
                    </tbody>
                </table>
            </div>
            <p className="an-note an-foot">Updates live after every sale. Starting purse is worked out as wallet left plus spend.</p>

            {tip && <div className="an-tip" style={{ left: tip.x + 12, top: tip.y + 12 }}>{tip.node}</div>}
        </main>
    );
};

export default AnalyticsPage;
