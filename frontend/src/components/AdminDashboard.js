import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuction } from '../AuctionContext';
import Lot from './Lot';
import { teamColor, inkOn, formatPrice, parseAmount, postJSON } from '../theme';

const CHIPS = [['+10 L', 1000000], ['+25 L', 2500000], ['+50 L', 5000000], ['+1 Cr', 10000000]];

const AdminDashboard = () => {
    const { user, role, loading, wallets, stagePlayer, player, lastSale, auctionDone } = useAuction();
    const navigate = useNavigate();
    const [tab, setTab] = useState('wallets');
    const [team, setTeam] = useState('');
    const [price, setPrice] = useState(0);
    const [custom, setCustom] = useState('');
    const [busy, setBusy] = useState(false);
    const [toast, setToast] = useState(null);
    const [purchases, setPurchases] = useState([]);

    useEffect(() => {
        if (loading) return;
        if (!user) navigate('/login', { replace: true });
        else if (role !== 'admin') navigate('/auction', { replace: true });
    }, [loading, user, role, navigate]);

    const say = (text, bad = false) => {
        setToast({ text, bad, id: Date.now() });
        setTimeout(() => setToast((t) => (t && t.text === text ? null : t)), 3500);
    };

    const loadPurchases = useCallback(() => {
        fetch('/api/admin/all_purchases').then(r => r.ok ? r.json() : []).then(setPurchases).catch(() => {});
    }, []);
    useEffect(() => { if (role === 'admin') loadPurchases(); }, [role, lastSale, loadPurchases]);

    // Each new lot starts at its base price with no buyer chosen
    useEffect(() => {
        if (player) { setPrice(player.price); setTeam(''); setCustom(''); }
    }, [player]);

    if (!user || role !== 'admin') return null;

    const teams = Object.keys(wallets).sort();
    const bump = (n) => setPrice((p) => Math.max(0, p + n));
    const setCustomPrice = (v) => {
        setCustom(v);
        const n = parseAmount(v);
        if (n !== null) setPrice(n);
    };

    const sell = async () => {
        setBusy(true);
        const { ok, data } = await postJSON('/api/admin/sell', { team_name: team, amount: price });
        setBusy(false);
        if (!ok) say(data.error || 'The sale did not go through.', true);
    };
    const pass = async () => {
        setBusy(true);
        const { ok, data } = await postJSON('/api/admin/skip');
        setBusy(false);
        if (ok) say('Marked unsold. Next player is up.');
        else say(data.error || 'Could not skip this player.', true);
    };

    const canSell = !!stagePlayer && !lastSale && team && price >= (player ? player.price : 0) && !busy;
    const richest = Math.max(1, ...Object.values(wallets));

    return (
        <main className="page admin-page">
            <div className="admin-grid">
                <section className="stage">
                    <Lot player={stagePlayer} sale={lastSale} done={auctionDone} />

                    {player && (
                        <div className="desk">
                            <div className="desk-block">
                                <h3>Who bought him?</h3>
                                <div className="tiles" role="radiogroup" aria-label="Buying team">
                                    {teams.map((t) => {
                                        const c = teamColor(t);
                                        const on = team === t;
                                        return (
                                            <button key={t} type="button" role="radio" aria-checked={on}
                                                className={`tile ${on ? 'on' : ''}`}
                                                style={{ '--team': c, '--ink': inkOn(c) }}
                                                onClick={() => setTeam(t)}>
                                                <b>{t}</b>
                                                <span className="money">{formatPrice(wallets[t])}</span>
                                            </button>
                                        );
                                    })}
                                    {teams.length === 0 && <p className="muted">No teams yet. Create them in the Teams tab.</p>}
                                </div>
                            </div>

                            <div className="desk-block">
                                <h3>Final price</h3>
                                <div className="price-row">
                                    <button className="btn btn-ghost" type="button" onClick={() => bump(-1000000)} aria-label="Lower by 10 lakh">−10 L</button>
                                    <output className="price money">{formatPrice(price)}</output>
                                    <button className="btn btn-ghost" type="button" onClick={() => bump(1000000)} aria-label="Raise by 10 lakh">+10 L</button>
                                </div>
                                <div className="chips">
                                    {CHIPS.map(([label, n]) => (
                                        <button key={label} type="button" className="chip" onClick={() => bump(n)}>{label}</button>
                                    ))}
                                    <button type="button" className="chip chip-quiet" onClick={() => { setPrice(player.price); setCustom(''); }}>Back to base</button>
                                    <input className="chip-input" placeholder="or type 2.5Cr" value={custom}
                                        onChange={(e) => setCustomPrice(e.target.value)} aria-label="Type a price" />
                                </div>
                            </div>

                            <div className="desk-actions">
                                <button className="btn btn-sell" disabled={!canSell} onClick={sell}>
                                    {team ? `Sell to ${team} for ${formatPrice(price)}` : 'Pick the buying team'}
                                </button>
                                <button className="btn btn-ghost" disabled={busy || !!lastSale} onClick={pass}>Mark unsold</button>
                            </div>
                        </div>
                    )}
                </section>

                <aside className="side">
                    <div className="tabs" role="tablist">
                        {[['wallets', 'Wallets'], ['sales', 'Sales'], ['teams', 'Teams'], ['account', 'Password']].map(([k, l]) => (
                            <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>
                        ))}
                    </div>

                    {tab === 'wallets' && (
                        <section className="panel">
                            <h3>Money left</h3>
                            <ul className="bars">
                                {teams.map((t) => (
                                    <li key={t}>
                                        <span className="bar-name">{t}</span>
                                        <span className="bar-track"><i style={{ width: `${(wallets[t] / richest) * 100}%`, background: teamColor(t) }} /></span>
                                        <span className="bar-val money">{formatPrice(wallets[t])}</span>
                                        <Link className="btn btn-ghost bar-view" to={`/auction/${encodeURIComponent(t)}`}>View page</Link>
                                    </li>
                                ))}
                            </ul>
                            {teams.length === 0 && <p className="muted">No teams yet.</p>}
                        </section>
                    )}

                    {tab === 'sales' && <SalesTab purchases={purchases} say={say} />}
                    {tab === 'teams' && <TeamsTab teams={teams} say={say} />}
                    {tab === 'account' && <PasswordTab say={say} />}
                </aside>
            </div>

            {toast && <div className={`toast ${toast.bad ? 'bad' : ''}`} role="status" key={toast.id}>{toast.text}</div>}
        </main>
    );
};

const SalesTab = ({ purchases, say }) => {
    const download = async () => {
        const res = await fetch('/api/admin/download_purchases_csv');
        if (!res.ok) return say('Could not download the file.', true);
        const url = URL.createObjectURL(await res.blob());
        const a = Object.assign(document.createElement('a'), { href: url, download: 'purchase_history.csv' });
        document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
    };
    return (
        <section className="panel">
            <h3>Every sale</h3>
            {purchases.length === 0 ? <p className="muted">Nothing sold yet.</p> : (
                <ul className="feed tall">
                    {purchases.map((p, i) => (
                        <li key={i}>
                            <i style={{ background: teamColor(p.team_name) }} />
                            <span><b>{p.player_name}</b> to {p.team_name}</span>
                            <em className="money">{formatPrice(p.amount)}</em>
                        </li>
                    ))}
                </ul>
            )}
            <button className="btn btn-ghost" onClick={download}>Download as CSV</button>
        </section>
    );
};

const TeamsTab = ({ teams, say }) => {
    const [f, setF] = useState({ name: '', password: '', wallet: '100Cr' });
    const [w, setW] = useState({ team: '', amount: '' });
    const [r, setR] = useState({ team: '', password: '' });

    const create = async (e) => {
        e.preventDefault();
        const wallet = parseAmount(f.wallet);
        if (wallet === null) return say('Enter the wallet like 100Cr or 5000L.', true);
        const { ok, data } = await postJSON('/api/admin/teams', { team_name: f.name, password: f.password, wallet });
        if (ok) { say(`${f.name} created.`); setF({ ...f, name: '', password: '' }); }
        else say(data.error || 'Could not create the team.', true);
    };
    const setWallet = async (e) => {
        e.preventDefault();
        const wallet = parseAmount(w.amount);
        if (!w.team || wallet === null) return say('Pick a team and enter the wallet like 90Cr.', true);
        const { ok, data } = await postJSON('/api/admin/set_wallet', { team_name: w.team, wallet });
        if (ok) { say(`${w.team} wallet updated.`); setW({ ...w, amount: '' }); }
        else say(data.error || 'Could not update the wallet.', true);
    };
    const reset = async (e) => {
        e.preventDefault();
        const { ok, data } = await postJSON('/api/admin/change_password', { team_name: r.team, new_password: r.password });
        if (ok) { say(`Password for ${r.team} reset.`); setR({ ...r, password: '' }); }
        else say(data.error || 'Could not reset the password.', true);
    };
    const options = teams.map((t) => <option key={t} value={t}>{t}</option>);

    return (
        <>
            <form className="panel" onSubmit={create}>
                <h3>Create a team</h3>
                <input placeholder="Team name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required />
                <input type="password" placeholder="Password for the team" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} required />
                <input placeholder="Starting wallet, e.g. 100Cr" value={f.wallet} onChange={(e) => setF({ ...f, wallet: e.target.value })} required />
                <button className="btn btn-primary">Create team</button>
            </form>
            <form className="panel" onSubmit={setWallet}>
                <h3>Change a wallet</h3>
                <select value={w.team} onChange={(e) => setW({ ...w, team: e.target.value })} required><option value="">Choose a team</option>{options}</select>
                <input placeholder="New wallet, e.g. 90Cr" value={w.amount} onChange={(e) => setW({ ...w, amount: e.target.value })} required />
                <button className="btn btn-ghost">Update wallet</button>
            </form>
            <form className="panel" onSubmit={reset}>
                <h3>Reset a team's password</h3>
                <select value={r.team} onChange={(e) => setR({ ...r, team: e.target.value })} required><option value="">Choose a team</option>{options}</select>
                <input type="password" placeholder="New password" value={r.password} onChange={(e) => setR({ ...r, password: e.target.value })} required />
                <button className="btn btn-ghost">Reset password</button>
            </form>
        </>
    );
};

const PasswordTab = ({ say }) => {
    const [p, setP] = useState({ current: '', next: '' });
    const submit = async (e) => {
        e.preventDefault();
        const { ok, data } = await postJSON('/auth/change_password', { current_password: p.current, new_password: p.next });
        if (ok) { say('Your password is changed.'); setP({ current: '', next: '' }); }
        else say(data.error || 'Could not change the password.', true);
    };
    return (
        <form className="panel" onSubmit={submit}>
            <h3>Change your password</h3>
            <input type="password" placeholder="Current password" value={p.current} onChange={(e) => setP({ ...p, current: e.target.value })} required autoComplete="current-password" />
            <input type="password" placeholder="New password (4+ characters)" value={p.next} onChange={(e) => setP({ ...p, next: e.target.value })} required autoComplete="new-password" />
            <button className="btn btn-primary">Change password</button>
        </form>
    );
};

export default AdminDashboard;
