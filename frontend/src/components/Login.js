import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuction } from '../AuctionContext';

const Login = () => {
    const [name, setName] = useState('');
    const [password, setPassword] = useState('');
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);
    const { user, role, loading, refreshAuth } = useAuction();
    const navigate = useNavigate();

    useEffect(() => {
        if (!loading && user) navigate(role === 'admin' ? '/admin/dashboard' : `/auction/${encodeURIComponent(user)}`, { replace: true });
    }, [loading, user, role, navigate]);

    const submit = async (e) => {
        e.preventDefault();
        setError(''); setBusy(true);
        try {
            const res = await fetch('/auth/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ team_name: name.trim(), password }),
            });
            const data = await res.json();
            if (res.ok) await refreshAuth();
            else setError(data.error || 'Login failed. Check your team name and password.');
        } catch {
            setError('Cannot reach the server. Check your connection and try again.');
        }
        setBusy(false);
    };

    return (
        <main className="login">
            <section className="login-hero" aria-hidden="true">
                <p className="login-year">2026</p>
                <h1>Auction<br />night</h1>
                <div className="login-balls"><i /><i /><i /></div>
            </section>
            <form className="login-card" onSubmit={submit}>
                <h2>Log in to your team</h2>
                <p className="muted">Your auctioneer gave you a team name and password.</p>
                <label htmlFor="team">Team name</label>
                <input id="team" value={name} onChange={(e) => setName(e.target.value)} autoComplete="username" required autoFocus />
                <label htmlFor="pw">Password</label>
                <input id="pw" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
                {error && <p className="form-error" role="alert">{error}</p>}
                <button className="btn btn-primary" disabled={busy}>{busy ? 'Logging in…' : 'Log in'}</button>
            </form>
        </main>
    );
};

export default Login;
