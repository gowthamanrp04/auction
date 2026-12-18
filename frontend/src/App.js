import React from 'react';
import { BrowserRouter as Router, Route, Routes, Navigate } from 'react-router-dom';
import { AuctionProvider, useAuction } from './AuctionContext';
import TopBar from './components/TopBar';
import Login from './components/Login';
import TeamPage from './components/TeamPage';
import AdminDashboard from './components/AdminDashboard';
import AnalyticsPage from './analytics/AnalyticsPage';
import SuggestionsPage from './suggestions/SuggestionsPage';
import './App.css';

// /auction on its own sends each team to its own address, /auction/CSK
const AuctionHome = () => {
    const { user, role, loading } = useAuction();
    if (loading) return null;
    if (!user) return <Navigate to="/login" replace />;
    if (role === 'admin') return <Navigate to="/admin/dashboard" replace />;
    return <Navigate to={`/auction/${encodeURIComponent(user)}`} replace />;
};

const Shell = () => {
    const { user } = useAuction();
    return (
        <>
            {user && <TopBar />}
            <Routes>
                <Route path="/" element={<Login />} />
                <Route path="/login" element={<Login />} />
                <Route path="/auction" element={<AuctionHome />} />
                <Route path="/auction/:team" element={<TeamPage />} />
                <Route path="/auction/:team/analytics" element={<AnalyticsPage />} />
                <Route path="/auction/:team/suggestions" element={<SuggestionsPage />} />
                <Route path="/admin/dashboard" element={<AdminDashboard />} />
                <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
        </>
    );
};

const App = () => (
    <Router>
        <AuctionProvider>
            <Shell />
        </AuctionProvider>
    </Router>
);

export default App;
