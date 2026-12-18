import { useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useAuction } from '../AuctionContext';

// Works out which team a /auction/:team... address is about, and keeps people on addresses they may open.
// A team can only open its own address. The admin can open any team's (matched ignoring case).
// `suffix` is what follows the team name in the address, e.g. '' or '/analytics'.
const useViewTeam = (suffix = '') => {
    const { user, role, loading, wallets } = useAuction();
    const { team: teamParam } = useParams();
    const navigate = useNavigate();
    const isAdmin = role === 'admin';

    const teamNames = Object.keys(wallets);
    const viewTeam = isAdmin
        ? teamNames.find(n => n.toLowerCase() === (teamParam || '').toLowerCase()) || null
        : user;
    const teamsKnown = !isAdmin || teamNames.length > 0;
    const notFound = isAdmin && teamsKnown && !viewTeam;

    useEffect(() => {
        if (loading) return;
        const go = (name) => navigate(`/auction/${encodeURIComponent(name)}${suffix}`, { replace: true });
        if (!user) navigate('/login', { replace: true });
        else if (!isAdmin && teamParam !== user) go(user);
        else if (isAdmin && viewTeam && teamParam !== viewTeam) go(viewTeam);
    }, [loading, user, isAdmin, teamParam, viewTeam, suffix, navigate]);

    return { user, isAdmin, loading, viewTeam, teamParam, notFound };
};

export default useViewTeam;
