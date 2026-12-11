import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';

const Login = () => {
    const [teamName, setTeamName] = useState('');
    const [password, setPassword] = useState('');
    const [error, setError] = useState('');
    const navigate = useNavigate();

    const handleSubmit = async (event) => {
        event.preventDefault();
        setError('');

        try {
            const response = await fetch('/auth/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ team_name: teamName, password })
            });

            const data = await response.json();

            if (response.ok) {
                console.log('Login successful:', data);
                // Store token/session info if needed, or rely on server-side sessions
                if (data.role === 'admin') {
                    navigate('/admin/dashboard'); // Redirect admin to admin dashboard
                } else {
                    navigate(`/auction/${teamName}`); // Redirect user to their auction page
                }
            } else {
                setError(data.error || 'Login failed');
            }
        } catch (err) {
            console.error('Login error:', err);
            setError('Network error or server unreachable');
        }
    };

    return (
        <div className="hero">
            <div className="card">
                <h3>Team Login</h3>
                <form onSubmit={handleSubmit}>
                    <div className="form-group">
                        <label htmlFor="team-name" className="form-label">Team Name</label>
                        <input
                            type="text"
                            id="team-name"
                            className="form-input"
                            value={teamName}
                            onChange={(e) => setTeamName(e.target.value)}
                            required
                        />
                    </div>
                    <div className="form-group">
                        <label htmlFor="password" className="form-label">Password</label>
                        <input
                            type="password"
                            id="password"
                            className="form-input"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            required
                        />
                    </div>
                    {error && <p style={{ color: 'red', marginBottom: '15px' }}>{error}</p>}
                    <button type="submit" className="btn btn-primary">Login</button>
                </form>
                <p style={{ marginTop: '20px', color: '#d7d7d7' }}>
                    Don't have an account? <a href="/register" style={{ color: '#ffd700', textDecoration: 'none' }}>Register here</a>
                </p>
            </div>
        </div>
    );
};

export default Login;

