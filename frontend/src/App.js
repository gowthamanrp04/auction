import React from 'react';
import { BrowserRouter as Router, Route, Routes } from 'react-router-dom';
import Navbar from './components/Navbar';
import Home from './components/Home';
import Auction from './components/Auction';
import Login from './components/Login';
import Register from './components/Register';
import AdminDashboard from './components/AdminDashboard';
import './App.css'; // Assuming you'll adapt the original CSS into this file

function App() {
  return (
    <Router>
      <div className="App">
        <Navbar />
        {/* NEWS TICKER */}
        <div className="news-ticker">
            <span className="news-text">🏏 Breaking: IPL Auction 2026 • Highest Bid Expected for Star Players • Teams Preparing
                Their Strategies • Live Updates Coming Soon...</span>
        </div>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/auction/:user" element={<Auction />} />
          <Route path="/admin/dashboard" element={<AdminDashboard />} />
          {/* Add other routes here as needed */}
        </Routes>
      </div>
    </Router>
  );
}

export default App;
