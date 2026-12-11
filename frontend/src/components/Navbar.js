import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';

const Navbar = () => {
    const [loggedInUser, setLoggedInUser] = useState(null);
    const [userRole, setUserRole] = useState(null);
    const navigate = useNavigate();

    useEffect(() => {
        const checkLoginStatus = async () => {
            try {
                const response = await fetch('/auth/status');
                const data = await response.json();
                if (data.logged_in) {
                    setLoggedInUser(data.team_name);
                    setUserRole(data.role);
                } else {
                    setLoggedInUser(null);
                    setUserRole(null);
                }
            } catch (error) {
                console.error('Error checking login status:', error);
                setLoggedInUser(null);
                setUserRole(null);
            }
        };

        checkLoginStatus();
    }, []);

    const handleLogout = async () => {
        try {
            const response = await fetch('/auth/logout');
            if (response.ok) {
                setLoggedInUser(null);
                setUserRole(null);
                navigate('/login');
            } else {
                console.error('Logout failed');
            }
        } catch (error) {
            console.error('Logout error:', error);
        }
    };

    return (
        <div className="navbar">
            <img src="https://upload.wikimedia.org/wikipedia/en/4/41/Indian_Premier_League_Logo.png" alt="IPL Logo" />
            <div className="menu-toggle" onClick={() => {
                const navItems = document.getElementById('nav-items');
                if (navItems) navItems.classList.toggle('active');
            }}>
                <span></span>
                <span></span>
                <span></span>
            </div>
            <div className="nav-items" id="nav-items">
                <Link to="/">Home</Link>
                {loggedInUser ? (
                    <>
                        {userRole === 'admin' && <Link to="/admin/dashboard">Admin Dashboard</Link>}
                        <Link to={`/auction/${loggedInUser}`}>Auction</Link>
                        <button onClick={handleLogout} className="nav-link-button" style={{ background: 'none', border: 'none', color: '#d7d7d7', cursor: 'pointer', fontSize: 'inherit', fontFamily: 'inherit', fontWeight: 'inherit', padding: '0' }}>Logout ({loggedInUser})</button>
                    </>
                ) : (
                    <>
                        <Link to="/login">Login</Link>
                        <Link to="/register">Register</Link>
                    </>
                )}
                <Link to="#">Teams</Link>
                <Link to="#">Players</Link>
                <Link to="#">Stats</Link>
            </div>
        </div>
    );
};

export default Navbar;

