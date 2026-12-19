import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import useViewTeam from './useViewTeam';
import { useAuction, readCache, writeCache } from '../AuctionContext';
import Lot from './Lot';
import useCountUp from './useCountUp';
import { teamColor, inkOn, formatPrice } from '../theme';

const SQUAD_MAX = 25;
const BALANCE_ORDER = ['wicket_keeper', 'batsman', 'allrounder', 'bowler', 'uncapped', 'overseas'];

const TeamPage = () => {
    const { user, wallets, stagePlayer, lastSale, auctionDone, saleCount } = useAuction();
    const { isAdmin, viewTeam, teamParam, notFound } = useViewTeam();
    const [squad, setSquad] = useState([]);
    const [needs, setNeeds] = useState({});
    const [walletFallback, setWalletFallback] = useState(null);

    // Squad and needs refresh whenever any sale lands (cheap, and keeps them honest)
    useEffect(() => {
        if (!user || !viewTeam) return;
        const sKey = `auction.squad.${viewTeam}`, nKey = `auction.needs.${viewTeam}`;
        setSquad(readCache(sKey, [])); setNeeds(readCache(nKey, {}));
        let alive = true;
        fetch(`/api/purchase_history/${encodeURIComponent(viewTeam)}`).then(r => r.ok ? r.json() : null)
            .then(d => { if (alive && d) { setSquad(d); writeCache(sKey, d); } }).catch(() => {});
        fetch(`/api/squad_balance/${encodeURIComponent(viewTeam)}`).then(r => r.ok ? r.json() : null)
            .then(d => { if (alive && d) { setNeeds(d); writeCache(nKey, d); } }).catch(() => {});
        return () => { alive = false; };
    }, [user, viewTeam, saleCount]);

    useEffect(() => {
        if (!user || isAdmin) return;
        fetch('/api/my_wallet').then(r => r.json()).then(d => setWalletFallback(d.wallet)).catch(() => {});
    }, [user, isAdmin]);

    const downloadCsv = () => {
        const esc = v => { const t = String(v ?? ''); return /[",\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
        const rows = [['Player', 'Category', 'Type', 'Price', 'Purchased at']].concat(
            squad.map(p => [p.player_name, p.category, p.type, p.purchase_amount, p.purchased_at])
        );
        const csv = '\uFEFF' + rows.map(r => r.map(esc).join(',')).join('\r\n');
        const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
        const a = document.createElement('a');
        a.href = url;
        a.download = `${viewTeam}-players.csv`;
        document.body.appendChild(a); a.click(); a.remove();
        URL.revokeObjectURL(url);
    };

    const wallet = (viewTeam && wallets[viewTeam]) ?? walletFallback ?? 0;
    const shownWallet = useCountUp(wallet);
    if (!user) return null;
    if (notFound) {
        return (
            <main className="page team-page">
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
    const balance = BALANCE_ORDER.filter(k => needs[k]).map(k => ({ key: k, ...needs[k] }));
    const pct = Math.min(100, (squad.length / SQUAD_MAX) * 100);
    const myBuy = lastSale && lastSale.team === viewTeam;

    return (
        <main className="page team-page">
            <section className="team-banner" style={{ '--team': color, '--ink': inkOn(color) }}>
                <div>
                    <p className="banner-label">{isAdmin ? 'Viewing team (admin)' : 'Your team'}</p>
                    <h1 className="team-name">{viewTeam}</h1>
                    {isAdmin && <Link className="banner-back" to="/admin/dashboard">Back to dashboard</Link>}
                </div>
                <div className={`wallet ${myBuy ? 'pulse' : ''}`}>
                    <p className="banner-label">Wallet left</p>
                    <p className="wallet-amount money">{formatPrice(shownWallet)}</p>
                </div>
                <div className="squad-meter" aria-label={`Squad ${squad.length} of ${SQUAD_MAX}`}>
                    <p className="banner-label">Squad</p>
                    <p className="squad-count money">{squad.length}<span>/{SQUAD_MAX}</span></p>
                    <div className="bar"><i style={{ width: `${pct}%` }} /></div>
                </div>
            </section>

            <div className="team-grid">
                <section className="stage" aria-live="polite">
                    <Lot player={stagePlayer} sale={lastSale} done={auctionDone} me={viewTeam} />
                    <p className="stage-note">Bidding happens in the room. Watch here, the auctioneer will sell to the highest bidder.</p>
                </section>

                <aside className="side">
                    <section className="panel">
                        <h3>Squad balance</h3>
                        {balance.length === 0 ? <p className="muted">Loading squad rules.</p> : (
                            <ul className="balance">
                                {balance.map(r => {
                                    const short = r.count < r.min;
                                    return (
                                        <li key={r.key} className={short ? 'short' : 'ok'}>
                                            <span className="b-label">{r.label}</span>
                                            <b className="b-count money">{r.count}</b>
                                        </li>
                                    );
                                })}
                            </ul>
                        )}
                    </section>

                    <section className="panel">
                        <h3>{isAdmin ? 'Players' : 'Your players'}</h3>
                        {squad.length > 0 && (
                            <button type="button" className="btn btn-ghost" onClick={downloadCsv}>Download CSV</button>
                        )}
                        {squad.length === 0 ? (
                            <p className="muted">No players yet. Your first buy shows up here.</p>
                        ) : (
                            <ul className="roster">
                                {squad.map((p, i) => (
                                    <li key={i}>
                                        <span className="r-name">{p.player_name}</span>
                                        <span className="r-meta">{p.category}{/overseas/i.test(p.type || '') ? ', overseas' : ''}</span>
                                        <span className="r-price money">{formatPrice(p.purchase_amount)}</span>
                                    </li>
                                ))}
                            </ul>
                        )}
                    </section>
                </aside>
            </div>

            <footer className="team-foot">
                <Link className="analytics-link" to={`/auction/${encodeURIComponent(viewTeam)}/analytics`}>View analytics &rarr;</Link>
            </footer>
        </main>
    );
};

export default TeamPage;
