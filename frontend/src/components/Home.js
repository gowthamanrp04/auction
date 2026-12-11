import React from 'react';
import { Link } from 'react-router-dom';

const Home = () => {
    // This will be replaced with actual team data from the backend
    const teams = ['CSK', 'MI', 'RCB', 'KKR', 'SRH', 'LSG', 'GT', 'DC', 'PBKS', 'RR'];

    return (
        <div className="hero">
            <h1>IPL AUCTION 2026</h1>
            <h2>Welcome to the grand event!</h2>

            <div className="card">
                <h3>Get Started</h3>
                <p style={{ marginBottom: '20px', color: '#d7d7d7' }}>Login to your team account or register a new one.</p>
                <Link to="/login" className="btn btn-primary" style={{ display: 'block', textDecoration: 'none' }}>Login</Link>
                <Link to="/register" className="btn btn-secondary" style={{ display: 'block', textDecoration: 'none', marginTop: '15px' }}>Register</Link>
            </div>

            {/* Placeholder for Carousel and Team Cards - will be implemented later */}
            <div className="carousel">
                <p>Carousel Placeholder</p>
            </div>

            <div className="team-section">
                <h2>IPL Teams</h2>
                <div className="team-grid">
                    {teams.map(team => (
                        <div key={team} className="team-card">
                            <img src={`https://documents.iplt20.com/ipl/${team}/logos/Logooutline/${team}outline.png`} alt={team} />
                            <h3>{team}</h3>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    );
};

export default Home;

