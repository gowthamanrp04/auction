import React from 'react';
import { BrowserRouter as Router, Route, Routes, Navigate } from 'react-router-dom';
import { AuctionProvider, useAuction } from './AuctionContext';
import TopBar from './components/TopBar';
import Login from './components/Login';
import TeamPage from './components/TeamPage';
import AdminDashboard from './components/AdminDashboard';
import './App.css';

const Shell = () => {
    const { user } = useAuction();
    return (
        <>
            {user && <TopBar />}
            <Routes>
                <Route path="/" element={<Login />} />
                <Route path="/login" element={<Login />} />
                <Route path="/auction" element={<TeamPage />} />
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
