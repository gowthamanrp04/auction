import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import io from 'socket.io-client';

const Auction = () => {
    const { user } = useParams();
    const [player, setPlayer] = useState(null);
    const [wallets, setWallets] = useState({});
    const [bidAmount, setBidAmount] = useState('');
    const [purchaseHistory, setPurchaseHistory] = useState([]);
    const [requirements, setRequirements] = useState({});
    const [isAuctionFinished, setIsAuctionFinished] = useState(false);
    const [connectionStatus, setConnectionStatus] = useState('Connecting...');

    const formatPrice = (price) => {
        if (price >= 10000000) {
            return `₹${(price / 10000000).toFixed(2).replace(/\.0+$/, '')} Cr`;
        } else if (price >= 100000) {
            return `₹${(price / 100000).toFixed(2).replace(/\.0+$/, '')} L`;
        } else {
            return `₹${price.toString()}`;
        }
    };

    const showToast = (message) => {
        const toast = document.getElementById('toast');
        if (toast) {
            toast.textContent = message;
            toast.classList.add('show');
            setTimeout(() => toast.classList.remove('show'), 3000);
        }
    };

    useEffect(() => {
        const socket = io();

        socket.on('connect', () => {
            console.log('Connected to server');
            setConnectionStatus('Connected');
        });

        socket.on('disconnect', () => {
            console.log('Disconnected from server');
            setConnectionStatus('Disconnected');
        });

        socket.on('player_update', (data) => {
            if (data && data.player_name) {
                setPlayer(data);
                setIsAuctionFinished(false);
            } else {
                setPlayer(null);
                setIsAuctionFinished(true);
            }
        });

        socket.on('wallet_update', (data) => {
            setWallets(data);
        });

        socket.on('purchase_notification', (data) => {
            showToast(`${data.team} bought ${data.player_name} for ${formatPrice(data.amount)}!`);
            fetchCurrentUserPurchaseHistory();
            fetchTeamRequirements();
        });

        // Initial fetch
        fetchCurrentUserPurchaseHistory();
        fetchTeamRequirements();

        return () => {
            socket.disconnect();
        };
    }, [user]);

    const fetchCurrentUserPurchaseHistory = async () => {
        try {
            const response = await fetch(`/api/purchase_history/${user}`);
            const data = await response.json();
            setPurchaseHistory(data);
        } catch (error) {
            console.error('Error fetching purchase history:', error);
        }
    };

    const fetchTeamRequirements = async () => {
        try {
            const response = await fetch(`/api/requirements/${user}`);
            const data = await response.json();
            setRequirements(data);
        } catch (error) {
            console.error('Error fetching team requirements:', error);
        }
    };

    const submitBid = async (event) => {
        event.preventDefault();
        if (!player) return showToast('No player available to bid on.');

        let amountToSend = bidAmount.trim();
        const playerPrice = player.price;

        const lakh = 100000;
        const crore = 10000000;

        const bidPattern = /^\d+(\.\d+)?(L|Cr)?$/i;
        if (!bidPattern.test(amountToSend)) {
            showToast('Please enter a valid bid amount (e.g., 50L or 1.25Cr)');
            return;
        }

        if (amountToSend.match(/L$/i)) {
            amountToSend = parseFloat(amountToSend.slice(0, -1)) * lakh;
        } else if (amountToSend.match(/Cr$/i)) {
            amountToSend = parseFloat(amountToSend.slice(0, -2)) * crore;
        } else {
            amountToSend = parseFloat(amountToSend);
        }

        if (isNaN(amountToSend) || amountToSend <= 0 || amountToSend < playerPrice) {
            showToast(`Your bid must be at least ${formatPrice(playerPrice)}`);
            return;
        }

        try {
            const response = await fetch(`/api/buy/${encodeURIComponent(user)}/${encodeURIComponent(player.player_name)}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                body: new URLSearchParams({ bid_amount: Math.round(amountToSend) })
            });

            if (response.ok) {
                showToast('Bid placed successfully! 🎉');
                setBidAmount(''); // Clear bid input
            } else {
                const errorText = await response.text();
                showToast(`Error: ${errorText}`);
            }
        } catch (error) {
            showToast('Error placing bid. Please try again.');
            console.error('Error:', error);
        }
    };

    const notInterested = async () => {
        try {
            const response = await fetch(`/api/not_interested/${user}`, { method: 'POST' });
            const data = await response.json();

            if (data.status === "no_players") {
                showToast('No more players available');
                setIsAuctionFinished(true);
            } else {
                showToast('Player skipped');
                setBidAmount('');
            }
        } catch (error) {
            showToast('Error skipping player');
            console.error('Error:', error);
        }
    };

    const renderRequirements = () => {
        const requirementKeys = Object.keys(requirements);
        if (requirementKeys.length === 0) {
            return <div className="requirements-complete">✓ All minimum requirements met!</div>;
        }

        const categoryNames = {
            'uncapped': 'Uncapped',
            'wicket_keeper': 'Wicketkeeper',
            'batsman': 'Batter',
            'bowler': 'Bowler',
            'allrounder': 'All-rounder'
        };

        const pluralNames = {
            'uncapped': 'Uncapped',
            'wicket_keeper': 'Wicketkeepers',
            'batsman': 'Batters',
            'bowler': 'Bowlers',
            'allrounder': 'All-rounders'
        };

        return (
            <div className="requirements-grid">
                {requirementKeys.map(category => {
                    const count = requirements[category];
                    const displayName = count > 1 ? pluralNames[category] : categoryNames[category];
                    return (
                        <div key={category} className="requirement-badge">
                            Need {count} {displayName || category}
                        </div>
                    );
                })}
            </div>
        );
    };

    const totalPlayers = purchaseHistory.length;
    const squadSizeMax = 25; // From Config.MAX_SQUAD_SIZE
    const progressWidth = (totalPlayers / squadSizeMax) * 100;

    return (
        <div className="container">
            <div className="connection-status">
                <span className={`status-dot ${connectionStatus === 'Disconnected' ? 'disconnected' : ''}`}></span>
                <span id="status-text">{connectionStatus}</span>
            </div>

            <div className="header">
                <h1>IPL AUCTION 2026</h1>
                <div className="team-badge">{user}</div>
            </div>

            {isAuctionFinished ? (
                <div className="no-players">
                    <h2>🏆 Auction Complete!</h2>
                    <p>All players have been allocated. Check your squad below.</p>
                </div>
            ) : (
                <div className="main-grid">
                    {/* Wallet Balances */}
                    <div className="card">
                        <div className="card-title">💰 Team Wallets</div>
                        <div id="wallet-balances">
                            {Object.entries(wallets).map(([teamName, balance]) => (
                                <div key={teamName} className="wallet-item">
                                    <span className="wallet-team">{teamName}</span>
                                    <span className="wallet-amount">{formatPrice(balance)}</span>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Player Card */}
                    <div className="card player-card">
                        <div id="player-info">
                            {player ? (
                                <>
                                    <div className="player-image-container">
                                        <img src={player.image_url || 'https://via.placeholder.com/200?text=Player'}
                                            alt={player.player_name} className="player-image" />
                                    </div>
                                    <h2 className="player-name">{player.player_name}</h2>
                                    <div className="player-details">
                                        <div className="detail-item">
                                            <div className="detail-label">Base Price</div>
                                            <div className="detail-value">{formatPrice(player.price)}</div>
                                        </div>
                                        <div className="detail-item">
                                            <div className="detail-label">Category</div>
                                            <div className="detail-value">{player.category || 'N/A'}</div>
                                        </div>
                                        <div className="detail-item">
                                            <div className="detail-label">Type</div>
                                            <div className="detail-value">{player.type || 'N/A'}</div>
                                        </div>
                                        <div className="detail-item">
                                            <div className="detail-label">Status</div>
                                            <div className="detail-value">Available</div>
                                        </div>
                                    </div>
                                </>
                            ) : (
                                <p>Loading player...</p>
                            )}
                        </div>

                        <form id="bid-form" className="bid-form" onSubmit={submitBid}>
                            <div className="form-group">
                                <label htmlFor="bid-amount" className="form-label">Enter Your Bid</label>
                                <input type="text" id="bid-amount" className="form-input" placeholder="e.g., 50L or 1.5Cr"
                                    value={bidAmount} onChange={(e) => setBidAmount(e.target.value)} required />
                            </div>
                            <div className="button-group">
                                <button type="submit" className="btn btn-primary">Place Bid</button>
                                <button type="button" className="btn btn-secondary" onClick={notInterested}>Skip Player</button>
                            </div>
                        </form>
                    </div>

                    {/* Purchase History */}
                    <div className="card">
                        <div className="card-title">📋 Your Squad</div>
                        <div className="squad-progress">
                            <div className="progress-label">
                                <span>Squad Size</span>
                                <span id="squad-count">{totalPlayers}/{squadSizeMax}</span>
                            </div>
                            <div className="progress-bar">
                                <div className="progress-fill" style={{ width: `${progressWidth}%` }}></div>
                            </div>
                        </div>
                        <div className="team-requirements">
                            <div className="requirements-title">Team Requirements</div>
                            <div id="requirements-container">
                                {renderRequirements()}
                            </div>
                        </div>
                        <div className="history-scroll">
                            <table className="history-table" id="purchase-history">
                                <thead>
                                    <tr>
                                        <th>Player</th>
                                        <th>Category</th>
                                        <th>Price</th>
                                        <th>Type</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {purchaseHistory.length === 0 ? (
                                        <tr><td colSpan="4" style={{ textAlign: 'center', color: '#a0a0a0' }}>No players purchased yet</td></tr>
                                    ) : (
                                        purchaseHistory.map((purchase, index) => (
                                            <tr key={index} className={purchase.type && purchase.type.toLowerCase().includes('overseas') ? 'overseas-player' : ''}>
                                                <td>{purchase.player_name}</td>
                                                <td>{purchase.category || 'N/A'}</td>
                                                <td>{formatPrice(purchase.purchase_amount)}</td>
                                                <td>{purchase.type || 'N/A'}</td>
                                            </tr>
                                        ))
                                    )}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            )}

            <div className="toast" id="toast"></div>
        </div>
    );
};

export default Auction;
