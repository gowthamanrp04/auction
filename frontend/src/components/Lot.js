import React, { useState } from 'react';
import { formatPrice, teamColor, inkOn } from '../theme';

const initials = (name) => name.split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase();

const Photo = ({ player }) => {
    const [broken, setBroken] = useState(false);
    const usable = player.image_url && !/placeholder/i.test(player.image_url) && !broken;
    return (
        <div className="lot-photo">
            {usable
                ? <img src={player.image_url} alt="" onError={() => setBroken(true)} />
                : <span aria-hidden="true">{initials(player.player_name)}</span>}
        </div>
    );
};

const Confetti = ({ color }) => (
    <div className="confetti" aria-hidden="true">
        {Array.from({ length: 28 }, (_, i) => (
            <i key={i} style={{
                '--x': `${(Math.sin(i * 12.9898) * 0.5 + 0.5) * 100 - 50}vw`,
                '--y': `${-30 - ((i * 37) % 55)}vh`,
                '--r': `${(i * 83) % 720}deg`,
                '--d': `${(i % 7) * 40}ms`,
                background: i % 3 === 0 ? '#F2C14E' : i % 3 === 1 ? color : '#FFFBEF',
            }} />
        ))}
    </div>
);

// The lot ticket: whoever is up for auction, on every screen. A sale stamps over it.
const Lot = ({ player, sale, done, me }) => {
    const buyer = sale ? teamColor(sale.team) : null;
    const mine = sale && me && sale.team === me;

    if (!player) {
        return (
            <div className="lot lot-empty">
                <div className="lot-ticket">
                    <h2 className="lot-name">{done ? 'Auction complete' : 'Next player coming up'}</h2>
                    <p className="lot-sub">{done ? 'Every player has been sold or passed.' : 'The auctioneer is lining up the next lot.'}</p>
                </div>
            </div>
        );
    }

    const type = (player.type || '').toLowerCase().replace(/[^a-z]/g, ''); // 'UN CAPPED' counts as uncapped
    return (
        <div className={`lot ${sale ? 'is-sold' : ''}`}>
            <div className="lot-ticket" key={player.id}>
                <Photo player={player} />
                <h2 className="lot-name">{player.player_name}</h2>
                <div className="lot-tags">
                    <span className="tag">{player.category || 'Player'}</span>
                    <span className={`tag ${type.includes('overseas') ? 'tag-gold' : type.includes('uncapped') ? 'tag-green' : ''}`}>
                        {player.type || 'Capped'}
                    </span>
                </div>
                <div className="lot-base">
                    <span>Base price</span>
                    <strong className="money">{formatPrice(player.price)}</strong>
                </div>
            </div>
            {sale && (
                <div className="stamp" style={{ '--team': buyer, '--ink': inkOn(buyer) }} role="status">
                    <b>Sold!</b>
                    <span>{mine ? 'To you' : `To ${sale.team}`} for {formatPrice(sale.amount)}</span>
                </div>
            )}
            {mine && <Confetti color={buyer} />}
        </div>
    );
};

export default Lot;
