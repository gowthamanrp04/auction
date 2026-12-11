import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';

const Register = () => {
    const [teamName, setTeamName] = useState('');
    const [password, setPassword] = useState('');
    const [confirmPassword, setConfirmPassword] = useState('');
    const [error, setError] = useState('');
    const navigate = useNavigate();

    const handleSubmit = async (event) => {
        event.preventDefault();
        setError('');

        if (password !== confirmPassword) {
            setError('Passwords do not match');
            return;
        }

        try {
            const response = await fetch('/auth/register', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ team_name: teamName, password })
            });

            const data = await response.json();

            if (response.ok) {
                console.log('Registration successful:', data);
                navigate(`/auction/${teamName}`); // Redirect to auction page after registration
            } else {
                setError(data.error || 'Registration failed');
            }
        } catch (err) {
            console.error('Registration error:', err);
            setError('Network error or server unreachable');
        }
    };

    return (
        <div className="hero">
            <div className="card">
                <h3>Team Registration</h3>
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
                    <div className="form-group">
                        <label htmlFor="confirm-password" className="form-label">Confirm Password</label>
                        <input
                            type="password"
                            id="confirm-password"
                            className="form-input"
                            value={confirmPassword}
                            onChange={(e) => setConfirmPassword(e.target.value)}
                            required
                        />
                    </div>
                    {error && <p style={{ color: 'red', marginBottom: '15px' }}>{error}</p>}
                    <button type="submit" className="btn btn-primary">Register</button>
                </form>
                <p style={{ marginTop: '20px', color: '#d7d7d7' }}>
                    Already have an account? <a href="/login" style={{ color: '#ffd700', textDecoration: 'none' }}>Login here</a>
                </p>
            </div>
        </div>
    );
};

export default Register;

