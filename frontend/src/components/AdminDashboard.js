import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

const AdminDashboard = () => {
    const [wallets, setWallets] = useState({});
    const [purchases, setPurchases] = useState([]);
    const [teams, setTeams] = useState([]); // To manage users/teams for password/role change
    const [selectedTeam, setSelectedTeam] = useState('');
    const [newPassword, setNewPassword] = useState('');
    const [newRole, setNewRole] = useState('');
    const [message, setMessage] = useState('');
    const [error, setError] = useState('');
    const navigate = useNavigate();

    useEffect(() => {
        const checkAdminStatus = async () => {
            try {
                const response = await fetch('/auth/status');
                const data = await response.json();
                if (!data.logged_in || data.role !== 'admin') {
                    navigate('/login'); // Redirect to login if not admin
                }
            } catch (err) {
                console.error('Error checking admin status:', err);
                navigate('/login');
            }
        };
        checkAdminStatus();

        fetchData();
    }, [navigate]);

    const fetchData = async () => {
        try {
            const [walletsRes, purchasesRes] = await Promise.all([
                fetch('/api/admin/all_wallets'),
                fetch('/api/admin/all_purchases'),
            ]);

            if (walletsRes.ok) {
                const walletsData = await walletsRes.json();
                setWallets(walletsData);
                setTeams(Object.keys(walletsData));
            } else {
                setError(`Error fetching wallets: ${walletsRes.statusText}`);
            }

            if (purchasesRes.ok) {
                const purchasesData = await purchasesRes.json();
                setPurchases(purchasesData);
            } else {
                setError(`Error fetching purchases: ${purchasesRes.statusText}`);
            }
        } catch (err) {
            setError('Network error or server unreachable');
            console.error('Error fetching admin data:', err);
        }
    };

    const handlePasswordChange = async (event) => {
        event.preventDefault();
        setMessage('');
        setError('');

        if (!selectedTeam || !newPassword) {
            setError('Please select a team and enter a new password.');
            return;
        }

        try {
            const response = await fetch('/api/admin/change_password', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ team_name: selectedTeam, new_password: newPassword })
            });
            const data = await response.json();

            if (response.ok) {
                setMessage(data.message);
                setNewPassword('');
            } else {
                setError(data.error || 'Failed to change password');
            }
        } catch (err) {
            setError('Network error or server unreachable');
            console.error('Error changing password:', err);
        }
    };

    const handleRoleChange = async (event) => {
        event.preventDefault();
        setMessage('');
        setError('');

        if (!selectedTeam || !newRole) {
            setError('Please select a team and a new role.');
            return;
        }

        try {
            const response = await fetch('/api/admin/change_role', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ team_name: selectedTeam, new_role: newRole })
            });
            const data = await response.json();

            if (response.ok) {
                setMessage(data.message);
            } else {
                setError(data.error || 'Failed to change role');
            }
        } catch (err) {
            setError('Network error or server unreachable');
            console.error('Error changing role:', err);
        }
    };

    const handleDownloadCSV = async () => {
        try {
            const response = await fetch('/api/admin/download_purchases_csv');
            if (response.ok) {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = 'purchase_history.csv';
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(url);
                setMessage('CSV downloaded successfully!');
            } else {
                setError(`Error downloading CSV: ${response.statusText}`);
            }
        } catch (err) {
            setError('Network error or server unreachable');
            console.error('Error downloading CSV:', err);
        }
    };

    const formatPrice = (price) => {
        if (price >= 10000000) {
            return `₹${(price / 10000000).toFixed(2).replace(/\.0+$/, '')} Cr`;
        } else if (price >= 100000) {
            return `₹${(price / 100000).toFixed(2).replace(/\.0+$/, '')} L`;
        } else {
            return `₹${price.toString()}`;
        }
    };

    return (
        <div className="container">
            <div className="header">
                <h1>Admin Dashboard</h1>
                <div className="team-badge">Administrator</div>
            </div>

            {error && <p style={{ color: 'red', marginBottom: '15px' }}>{error}</p>}
            {message && <p style={{ color: 'green', marginBottom: '15px' }}>{message}</p>}

            <div className="main-grid" style={{ gridTemplateColumns: '1fr 1fr' }}>
                {/* User Management */}
                <div className="card">
                    <div className="card-title">User Management</div>
                    <form onSubmit={handlePasswordChange}>
                        <div className="form-group">
                            <label htmlFor="select-team" className="form-label">Select Team</label>
                            <select id="select-team" className="form-input" value={selectedTeam} onChange={(e) => setSelectedTeam(e.target.value)} required>
                                <option value="">-- Select a Team --</option>
                                {teams.map(team => (
                                    <option key={team} value={team}>{team}</option>
                                ))}
                            </select>
                        </div>
                        <div className="form-group">
                            <label htmlFor="new-password" className="form-label">New Password</label>
                            <input type="password" id="new-password" className="form-input" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required />
                        </div>
                        <button type="submit" className="btn btn-primary">Change Password</button>
                    </form>
                    <form onSubmit={handleRoleChange} style={{ marginTop: '20px' }}>
                        <div className="form-group">
                            <label htmlFor="select-role" className="form-label">Change Role</label>
                            <select id="select-role" className="form-input" value={newRole} onChange={(e) => setNewRole(e.target.value)} required>
                                <option value="">-- Select Role --</option>
                                <option value="user">User</option>
                                <option value="admin">Admin</option>
                            </select>
                        </div>
                        <button type="submit" className="btn btn-secondary">Update Role</button>
                    </form>
                </div>

                {/* Global Data View */}
                <div className="card">
                    <div className="card-title">Global Auction Data</div>
                    <h4>Team Wallets</h4>
                    <div id="wallet-balances" style={{ marginBottom: '20px' }}>
                        {Object.entries(wallets).map(([teamName, balance]) => (
                            <div key={teamName} className="wallet-item">
                                <span className="wallet-team">{teamName}</span>
                                <span className="wallet-amount">{formatPrice(balance)}</span>
                            </div>
                        ))}
                    </div>

                    <h4>All Purchase History</h4>
                    <div className="history-scroll" style={{ maxHeight: '300px' }}>
                        <table className="history-table">
                            <thead>
                                <tr>
                                    <th>Team</th>
                                    <th>Player</th>
                                    <th>Price</th>
                                </tr>
                            </thead>
                            <tbody>
                                {purchases.length === 0 ? (
                                    <tr><td colSpan="3" style={{ textAlign: 'center', color: '#a0a0a0' }}>No purchases yet</td></tr>
                                ) : (
                                    purchases.map((purchase, index) => (
                                        <tr key={index}>
                                            <td>{purchase.team_name}</td>
                                            <td>{purchase.player_name}</td>
                                            <td>{formatPrice(purchase.amount)}</td>
                                        </tr>
                                    ))
                                )}
                            </tbody>
                        </table>
                    </div>
                    <button onClick={handleDownloadCSV} className="btn btn-primary" style={{ marginTop: '20px' }}>Download Purchase History (CSV)</button>
                </div>
            </div>
        </div>
    );
};

export default AdminDashboard;

