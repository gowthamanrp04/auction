import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuction } from '../AuctionContext';
import Lot from './Lot';
import useCountUp from './useCountUp';
import { teamColor, inkOn, formatPrice } from '../theme';

const SQUAD_MAX = 25;
const NEED_LABEL = {
    uncapped: ['uncapped player', 'uncapped players'],
    wicket_keeper: ['wicketkeeper', 'wicketkeepers'],
    batsman: ['batter', 'batters'],
    bowler: ['bowler', 'bowlers'],
    allrounder: ['all-rounder', 'all-rounders'],
};

const TeamPage = () => {
    const { user, role, loading, wallets, stagePlayer, lastSale, auctionDone, sales } = useAuction();
    const navigate = useNavigate();
    const [squad, setSquad] = useState([]);
    const [needs, setNeeds] = useState({});
    const [walletFallback, setWalletFallback] = useState(null);

    useEffect(() => {
        if (loading) return;
        if (!user) navigate('/login', { replace: true });
        else if (role === 'admin') navigate('/admin/dashboard', { replace: true });
    }, [loading, user, role, navigate]);

    // Squad and needs refresh whenever any sale lands (cheap, and keeps them honest)
    useEffect(() => {
        if (!user || role === 'admin') return;
        fetch(`/api/purchase_history/${encodeURIComponent(user)}`).then(r => r.ok ? r.json() : []).then(setSquad).catch(() => {});
        fetch(`/api/requirements/${encodeURIComponent(user)}`).then(r => r.ok ? r.json() : {}).then(setNeeds).catch(() => {});
    }, [user, role, sales.length]);

    useEffect(() => {
        if (!user || role === 'admin') return;
        fetch('/api/my_wallet').then(r => r.json()).then(d => setWalletFallback(d.wallet)).catch(() => {});
    }, [user, role]);

    const wallet = wallets[user] ?? walletFallback ?? 0;
    const shownWallet = useCountUp(wallet);
    if (!user || role === 'admin') return null;

    const color = teamColor(user);
    const needEntries = Object.entries(needs);
    const pct = Math.min(100, (squad.length / SQUAD_MAX) * 100);
    const myBuy = lastSale && lastSale.team === user;

    return (
        <main className="page team-page">
            <section className="team-banner" style={{ '--team': color, '--ink': inkOn(color) }}>
                <div>
                    <p className="banner-label">Your team</p>
                    <h1 className="team-name">{user}</h1>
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
                    <Lot player={stagePlayer} sale={lastSale} done={auctionDone} me={user} />
                    <p className="stage-note">Bidding happens in the room. Watch here, the auctioneer will sell to the highest bidder.</p>
                </section>

                <aside className="side">
                    <section className="panel">
                        <h3>Still needed</h3>
                        {needEntries.length === 0 ? (
                            <p className="muted">Every minimum role is covered.</p>
                        ) : (
                            <ul className="needs">
                                {needEntries.map(([k, n]) => (
                                    <li key={k}><b>{n}</b> {(NEED_LABEL[k] || [k, k])[n === 1 ? 0 : 1]}</li>
                                ))}
                            </ul>
                        )}
                    </section>

                    <section className="panel">
                        <h3>Your players</h3>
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

                    <section className="panel">
                        <h3>Sold so far</h3>
                        {sales.length === 0 ? <p className="muted">Nothing sold yet.</p> : (
                            <ul className="feed">
                                {sales.slice(0, 8).map((s, i) => (
                                    <li key={i}>
                                        <i style={{ background: teamColor(s.team) }} />
                                        <span><b>{s.player_name}</b> to {s.team}</span>
                                        <em className="money">{formatPrice(s.amount)}</em>
                                    </li>
                                ))}
                            </ul>
                        )}
                    </section>
                </aside>
            </div>
        </main>
    );
};

export default TeamPage;
