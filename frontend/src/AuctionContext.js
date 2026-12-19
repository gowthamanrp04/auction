import React, { createContext, useContext, useEffect, useRef, useState, useCallback } from 'react';
import io from 'socket.io-client';
import { playSale } from './sound';

const Ctx = createContext(null);
export const useAuction = () => useContext(Ctx);

const SALE_MS = 2800;

// Last-seen values are kept for the tab so a refresh paints instantly, then the live data replaces them.
export const readCache = (key, fallback) => {
    try { const v = sessionStorage.getItem(key); return v ? JSON.parse(v) : fallback; } catch { return fallback; }
};
export const writeCache = (key, value) => {
    try { sessionStorage.setItem(key, JSON.stringify(value)); } catch { /* storage full or blocked: skip */ }
};

// One place that knows who is logged in and owns the single live socket.
export const AuctionProvider = ({ children }) => {
    const [auth, setAuth] = useState({ loading: true, user: null, role: null });
    const [connected, setConnected] = useState(false);
    const [player, setPlayer] = useState(null);       // what the server says is up now
    const [stagePlayer, setStagePlayer] = useState(null); // what the lot shows (waits for the stamp)
    const [auctionDone, setAuctionDone] = useState(false);
    const [wallets, setWallets] = useState(() => readCache('auction.wallets', {}));
    const [sales, setSales] = useState([]);
    const [saleCount, setSaleCount] = useState(0);
    const [lastSale, setLastSale] = useState(null);
    const saleTimer = useRef(null);
    const saleActive = useRef(false);
    const latestPlayer = useRef(null);

    const refreshAuth = useCallback(async () => {
        try {
            const r = await fetch('/auth/status');
            const d = await r.json();
            setAuth(d.logged_in ? { loading: false, user: d.team_name, role: d.role } : { loading: false, user: null, role: null });
        } catch {
            setAuth({ loading: false, user: null, role: null });
        }
    }, []);

    useEffect(() => { refreshAuth(); }, [refreshAuth]);

    const logout = useCallback(async () => {
        await fetch('/auth/logout');
        try { sessionStorage.clear(); } catch { /* ignore */ }
        setAuth({ loading: false, user: null, role: null });
    }, []);

    useEffect(() => {
        if (!auth.user) return undefined;
        let alive = true;

        if (auth.role === 'admin') fetch('/api/recent_sales').then(r => r.ok ? r.json() : []).then(d => alive && setSales(d)).catch(() => {});

        const socket = io({ transports: ['websocket'] }); // skip the slow HTTP-polling handshake
        socket.on('connect', () => setConnected(true));
        socket.on('disconnect', () => setConnected(false));
        socket.on('player_update', (p) => {
            const next = p && p.player_name ? p : null;
            latestPlayer.current = next;
            setPlayer(next);
            setAuctionDone(!next);
            if (!saleActive.current) setStagePlayer(next);
        });
        socket.on('wallet_update', (w) => { setWallets(w); writeCache('auction.wallets', w); });
        socket.on('purchase_notification', (s) => {
            const sale = { ...s, id: Date.now() };
            playSale(auth.role !== 'admin' && s.team === auth.user);
            setSaleCount((n) => n + 1);
            if (auth.role === 'admin') setSales((prev) => [{ team: s.team, player_name: s.player_name, amount: s.amount }, ...prev].slice(0, 15));
            setLastSale(sale);
            saleActive.current = true;
            clearTimeout(saleTimer.current);
            saleTimer.current = setTimeout(() => {
                saleActive.current = false;
                setLastSale(null);
                setStagePlayer(latestPlayer.current);
            }, SALE_MS);
        });

        return () => {
            alive = false;
            clearTimeout(saleTimer.current);
            saleActive.current = false;
            socket.disconnect();
            setConnected(false);
            setPlayer(null); setStagePlayer(null); setSales([]); setLastSale(null);
        };
    }, [auth.user, auth.role]);

    return (
        <Ctx.Provider value={{ ...auth, refreshAuth, logout, connected, player, stagePlayer, auctionDone, wallets, sales, saleCount, lastSale }}>
            {children}
        </Ctx.Provider>
    );
};
