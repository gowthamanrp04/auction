// Pure maths for the analytics page. No React in here, so it is easy to test.
import { formatPrice } from '../theme';

export const CR = 10000000;
const FLOOR = 2000000; // assumed base price (₹0.2 Cr) for players still to be bought
export const ROLES = [
    ['batsman', 'Batsmen'], ['wicket_keeper', 'Wicketkeepers'], ['allrounder', 'All-rounders'], ['bowler', 'Bowlers'],
];
const SINGULAR = { batsman: 'batsman', wicket_keeper: 'wicketkeeper', allrounder: 'all-rounder', bowler: 'bowler' };
const sum = (a, f) => a.reduce((s, x) => s + f(x), 0);

export function buildAnalytics(d) {
    const rules = d.rules;
    const P = d.purchases.map(p => ({ ...p, x: p.base_price ? p.amount / p.base_price : 1 }));
    const n = P.length;
    const spent = sum(P, p => p.amount);
    const left = d.wallet;
    const start = d.start_purse;
    const open = Math.max(0, d.max_squad - n);
    const avg = n ? spent / n : 0;
    const prem = n ? sum(P, p => p.x) / n : 0;

    const count = (f) => P.filter(f).length;
    const roleCount = Object.fromEntries(ROLES.map(([k]) => [k, count(p => p.role === k)]));
    const overseas = count(p => p.overseas);
    const uncapped = count(p => p.uncapped);

    const byRole = ROLES.map(([k, label]) => {
        const a = P.filter(p => p.role === k);
        const t = sum(a, p => p.amount);
        return { key: k, label, count: a.length, spent: t, avg: a.length ? t / a.length : 0, share: spent ? t / spent : 0 };
    });

    const roleDeficits = ROLES.reduce((s, [k]) => s + Math.max(0, rules[k].min - roleCount[k]), 0);
    const uncappedDeficit = Math.max(0, rules.uncapped.min - uncapped);
    // Same idea as the server: roles are exclusive, uncapped overlaps with a role
    const slotsNeeded = Math.max(roleDeficits, uncappedDeficit);
    const reserve = slotsNeeded * FLOOR;
    const plan = {
        left, open, roleDeficits, uncappedDeficit, slotsNeeded, reserve,
        freeRoom: Math.max(0, left - reserve),
        maxSafeBid: Math.max(0, left - Math.max(0, slotsNeeded - 1) * FLOOR),
        perSlot: open ? left / open : 0,
        evenPace: start / d.max_squad,
    };

    const top2 = [...P].sort((a, b) => b.amount - a.amount).slice(0, 2);
    const concentration = spent ? sum(top2, p => p.amount) / spent : 0;

    let rem = start;
    const burn = [{ i: 0, left: start }].concat(P.map((p, i) => { rem -= p.amount; return { i: i + 1, left: rem, p }; }));

    const bins = [[0, 1, '<1'], [1, 3, '1–3'], [3, 6, '3–6'], [6, 10, '6–10'], [10, Infinity, '10+']]
        .map(([lo, hi, label]) => ({ label, count: P.filter(p => p.amount / CR >= lo && p.amount / CR < hi).length }));

    return { P, n, spent, left, start, open, avg, prem, roleCount, overseas, uncapped, byRole, plan, top2, concentration, burn, bins };
}

export function buildInsights(a, d) {
    const out = [];
    const rules = d.rules;
    const short = ROLES.map(([k, label]) => [k, rules[k].min - a.roleCount[k], label.toLowerCase()]).filter(x => x[1] > 0);
    if (short.length) {
        out.push({ warn: true, text: `You still need ${short.map(([k, c, plural]) => `${c} ${c > 1 ? plural : SINGULAR[k]}`).join(' and ')} to meet the minimums, with ${formatPrice(a.left)} left.` });
    }
    if (a.uncapped < rules.uncapped.min) {
        out.push({ warn: true, text: `${rules.uncapped.min - a.uncapped} more uncapped player${rules.uncapped.min - a.uncapped > 1 ? 's' : ''} needed (minimum ${rules.uncapped.min}).` });
    }
    if (a.open > 0) {
        const slow = a.plan.perSlot < a.plan.evenPace;
        out.push({ warn: slow && a.plan.perSlot < a.plan.evenPace * 0.6, text: `Wallet per open slot is ${formatPrice(a.plan.perSlot)}, against ${formatPrice(a.plan.evenPace)} at an even pace.${slow ? ' Expect to buy mostly near base price from here.' : ''}` });
    }
    if (a.top2.length === 2) {
        out.push({ warn: a.concentration > 0.35, text: `Your two biggest buys (${a.top2.map(p => p.player_name).join(', ')}) are ${Math.round(a.concentration * 100)}% of all spend.` });
    }
    const heavy = a.P.filter(p => p.x > 5);
    if (heavy.length) out.push({ warn: true, text: `${heavy.length} buy${heavy.length > 1 ? 's' : ''} went above 5× base price: ${heavy.map(p => p.player_name).join(', ')}.` });
    const lm = d.league && d.league.metrics.premium;
    if (lm) out.push({ warn: false, text: `Your average premium is ${a.prem.toFixed(1)}× base, against ${lm.league_avg.toFixed(1)}× for the other teams.` });
    const ov = a.P.filter(p => p.overseas);
    if (ov.length) out.push({ warn: false, text: `Overseas slots used: ${ov.length} of ${rules.overseas.max}, costing ${formatPrice(sum(ov, p => p.amount))} (${formatPrice(sum(ov, p => p.amount) / ov.length)} each).` });
    return out;
}
