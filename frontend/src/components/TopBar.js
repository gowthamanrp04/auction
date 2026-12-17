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

const TopBar = () => {
    const { user, role, logout, connected, wallets } = useAuction();
    const navigate = useNavigate();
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
                    <button className="btn btn-ghost" onClick={async () => { await logout(); navigate('/login'); }}>Log out</button>
                </div>
            </div>
            <Ticker wallets={wallets} />
        </header>
    );
};

export default TopBar;
