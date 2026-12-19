import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuction } from '../AuctionContext';
import { teamColor, inkOn, formatPrice } from '../theme';
import { isMuted, setMuted } from '../sound';

const Ticker = ({ wallets }) => {
    const names = Object.keys(wallets).sort((a, b) => a.localeCompare(b));
    if (names.length === 0) {
        return <div className="ticker"><span className="ticker-idle">Waiting for teams to join.</span></div>;
    }
    const items = names.map((name) => (
        <span className="ticker-item" key={name}>
            <i style={{ background: teamColor(name) }} />
            <span><b>{name}</b> {formatPrice(wallets[name])} left</span>
        </span>
    ));
    return (
        <div className="ticker" aria-label="Team wallets">
            <div className="ticker-track">{items}{items}</div>
        </div>
    );
};

const ChangePassword = ({ onClose }) => {
    const [f, setF] = useState({ current: '', next: '', confirm: '' });
    const [msg, setMsg] = useState(null);
    const [busy, setBusy] = useState(false);
    const submit = async (e) => {
        e.preventDefault();
        if (f.next !== f.confirm) { setMsg({ text: 'The new passwords do not match.', bad: true }); return; }
        setBusy(true);
        try {
            const res = await fetch('/auth/change_password', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ current_password: f.current, new_password: f.next }),
            });
            const data = await res.json().catch(() => ({}));
            if (res.ok) { setMsg({ text: 'Your password is changed.' }); setF({ current: '', next: '', confirm: '' }); }
            else setMsg({ text: data.error || 'Could not change the password.', bad: true });
        } catch (err) {
            setMsg({ text: 'Could not reach the server.', bad: true });
        }
        setBusy(false);
    };
    return (
        <div className="modal-back" onClick={onClose}>
            <form className="panel modal-card" onClick={(e) => e.stopPropagation()} onSubmit={submit}>
                <h3>Change your password</h3>
                <input type="password" placeholder="Current password" value={f.current} onChange={(e) => setF({ ...f, current: e.target.value })} required autoComplete="current-password" autoFocus />
                <input type="password" placeholder="New password (4+ characters)" value={f.next} onChange={(e) => setF({ ...f, next: e.target.value })} required minLength={4} autoComplete="new-password" />
                <input type="password" placeholder="Confirm new password" value={f.confirm} onChange={(e) => setF({ ...f, confirm: e.target.value })} required autoComplete="new-password" />
                {msg && <p className={msg.bad ? 'pw-msg bad' : 'pw-msg'} role="status">{msg.text}</p>}
                <div className="modal-actions">
                    <button type="button" className="btn btn-ghost" onClick={onClose}>Close</button>
                    <button className="btn btn-primary" disabled={busy}>Change password</button>
                </div>
            </form>
        </div>
    );
};

const TopBar = () => {
    const { user, role, logout, connected, wallets } = useAuction();
    const navigate = useNavigate();
    const [showPw, setShowPw] = useState(false);
    const [muted, setMutedState] = useState(isMuted());
    const toggleSound = () => { setMuted(!muted); setMutedState(!muted); };
    const color = user ? teamColor(user) : '#F2C14E';

    return (
        <header className="topbar-wrap">
            <div className="topbar">
                <div className="brand">IPL Auction <span>2026</span></div>
                <div className="topbar-right">
                    <span className={`live ${connected ? 'on' : ''}`} title={connected ? 'Live' : 'Reconnecting'}>
                        <i />{connected ? 'Live' : 'Reconnecting'}
                    </span>
                    <button className="btn btn-ghost sound" onClick={toggleSound} aria-pressed={!muted}
                        title={muted ? 'Turn sale sounds on' : 'Mute sale sounds'}>
                        {muted ? 'Sound off' : 'Sound on'}
                    </button>
                    <span className="who" style={role === 'admin' ? undefined : { background: color, color: inkOn(color) }}>
                        {role === 'admin' ? 'Auctioneer' : user}
                    </span>
                    {role !== 'admin' && <button className="btn btn-ghost" onClick={() => setShowPw(true)}>Change password</button>}
                    <button className="btn btn-ghost" onClick={async () => { await logout(); navigate('/login'); }}>Log out</button>
                </div>
            </div>
            <Ticker wallets={wallets} />
            {showPw && <ChangePassword onClose={() => setShowPw(false)} />}
        </header>
    );
};

export default TopBar;
