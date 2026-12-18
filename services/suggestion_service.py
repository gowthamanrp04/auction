from typing import Dict, List, Optional
from config import Config
from services import price_model as pm

FLOOR = 2000000          # assumed base price (20 L) of players a team still has to buy
STRETCH_SHARE = 0.4      # a likely price above this share of the wallet is "a stretch"
CHEAP_MULTIPLE = 1.5     # when a role is already covered, only bid up to this multiple of base


def rupees(n: float) -> str:
    """Same shape as the frontend's formatPrice: Rs 12.5 Cr, Rs 40 L."""
    n = float(n or 0)
    fmt = lambda v: f"{round(v, 2):g}"
    if n >= 10000000:
        return f"\u20b9{fmt(n / 10000000)} Cr"
    if n >= 100000:
        return f"\u20b9{fmt(n / 100000)} L"
    return f"\u20b9{int(n)}"


class SuggestionService:
    """Buy / skip advice for the player on the stage, from one team's point of view.

    Everything is worked out on the server. A team only ever receives its own advice plus
    anonymous aggregates (the price model, and similar sales without names or buyers).
    """

    def __init__(self, auction_service, purchase_repo, player_repo, team_repo):
        self.auction = auction_service
        self.purchase_repo = purchase_repo
        self.player_repo = player_repo
        self.team_repo = team_repo

    def get_suggestion(self, team_name: str) -> Dict:
        rows = self.purchase_repo.get_training_rows()
        model = pm.fit(rows)
        miss = pm.typical_miss(rows)
        wallet = int(self.team_repo.get_wallet_balance(team_name))
        total = self.purchase_repo.count_by_team(team_name)

        out = {
            'team': team_name,
            'wallet': wallet,
            'open_slots': max(0, Config.MAX_SQUAD_SIZE - total),
            'model': {
                'sales': model['n'],
                'confidence': pm.confidence(model['n']),
                'typical_miss': miss,
                'spread': pm.math.exp(pm.Z80 * model['sd']),
            },
            'squad': self.auction.get_squad_balance(team_name),
            'player': None, 'estimate': None, 'verdict': None, 'similar': [],
        }

        player = self.auction.get_current_player()
        if not player:
            return out

        role = pm.role_of(player.category)
        p_type = (player.type or '').lower()
        pool_left = sum(
            1 for p in self.player_repo.get_by_status('available')
            if p.id != player.id and pm.role_of(p.category) == role
        )
        out['player'] = {
            'id': player.id, 'name': player.player_name, 'category': player.category, 'type': player.type,
            'role': role, 'base_price': int(player.base_price),
            'overseas': 'overseas' in p_type, 'uncapped': 'uncapped' in p_type, 'pool_left': pool_left,
        }
        est = pm.predict(model, player.category, player.type, int(player.base_price))
        out['estimate'] = {
            'median': int(est['median']), 'low': int(est['low']), 'high': int(est['high']),
            'mu': est['mu'], 'sd': est['sd'], 'base_price': int(player.base_price),
            'premium': pm.math.exp(est['mu']),
            'drivers': pm.drivers(model, player.category, player.type, int(player.base_price)),
        }
        out['verdict'] = self._advise(team_name, player, role, est, wallet, total, pool_left)
        out['similar'] = self._similar(rows, player)
        return out

    def _similar(self, rows: List[Dict], player) -> List[Dict]:
        """Closest past sales of the same role and type. No names, no buyers."""
        role = pm.role_of(player.category)
        kind = lambda t: 'overseas' if 'overseas' in (t or '').lower() else 'uncapped' if 'uncapped' in (t or '').lower() else 'other'
        same = [r for r in rows if pm.role_of(r['category']) == role and kind(r['type']) == kind(player.type) and (r['base_price'] or 0) > 0]
        same.sort(key=lambda r: abs(pm.math.log(int(r['base_price']) / int(player.base_price))))
        return [{
            'role': r['category'], 'type': r['type'], 'base_price': int(r['base_price']),
            'amount': int(r['amount']), 'premium': int(r['amount']) / int(r['base_price']),
        } for r in same[:4]]

    def _advise(self, team_name, player, role, est, wallet, total, pool_left) -> Dict:
        limits = self.auction.role_limits()
        counts = self.purchase_repo.get_category_counts(team_name)
        base = int(player.base_price)
        p_type = (player.type or '').lower()
        uncapped = 'uncapped' in p_type
        open_slots = Config.MAX_SQUAD_SIZE - total
        reasons: List[Dict] = []

        have = counts.get(role, 0) if role else 0
        lim = limits.get(role) if role else None
        need_role = max(0, lim['min'] - have) if lim else 0
        need_unc = uncapped and counts.get('uncapped', 0) < Config.MIN_UNCAPPED_PLAYERS

        # What must still be bought AFTER this player, and so what the wallet has to keep in reserve
        after = dict(counts)
        if role:
            after[role] = after.get(role, 0) + 1
        if uncapped:
            after['uncapped'] = after.get('uncapped', 0) + 1
        role_def = sum(max(0, l['min'] - after.get(r, 0)) for r, l in limits.items())
        unc_def = max(0, Config.MIN_UNCAPPED_PLAYERS - after.get('uncapped', 0))
        still_needed = max(role_def, unc_def)
        remaining_after = open_slots - 1
        hard_ceiling = wallet - still_needed * FLOOR

        median, low = est['median'], est['low']
        label = None
        cap = None

        if open_slots <= 0:
            label = 'SKIP'
            reasons.append(('no', f"Your squad is full ({Config.MAX_SQUAD_SIZE} players)."))
        elif lim and have >= lim['max']:
            label = 'SKIP'
            reasons.append(('no', f"You already have the maximum of {lim['max']} {lim['label']}."))
        elif 'overseas' in p_type and counts.get('overseas', 0) >= Config.MAX_OVERSEAS_PLAYERS:
            label = 'SKIP'
            reasons.append(('no', f"Overseas limit reached ({Config.MAX_OVERSEAS_PLAYERS} of {Config.MAX_OVERSEAS_PLAYERS})."))
        elif still_needed > remaining_after:
            label = 'SKIP'
            reasons.append(('no', f"Buying him would leave {remaining_after} slots but you would still need {still_needed} more for your minimums."))
        elif hard_ceiling < base:
            label = 'SKIP'
            reasons.append(('no', f"After keeping money for the players you still must buy, you cannot afford his base price of {rupees(base)}."))
        elif low > hard_ceiling:
            label = 'SKIP'
            reasons.append(('no', f"He will likely cost {rupees(low)} or more, above your safe ceiling of {rupees(hard_ceiling)}."))
        elif need_role > 0 and pool_left <= need_role + 1:
            label = 'MUST BUY'
            reasons.append(('yes', f"Needed: you hold {have} of a minimum {lim['min']} {lim['label']}."))
            reasons.append(('no', f"Scarce: only {pool_left} more {lim['label']} left to be auctioned."))
        elif (need_role > 0 or need_unc) and median > wallet * STRETCH_SHARE:
            label = 'STRETCH'
            cap = wallet * STRETCH_SHARE
            reasons.append(('yes', self._need_text(need_role, need_unc, have, lim)))
            reasons.append(('no', f"The likely price is {round(median / wallet * 100)}% of your wallet, which would starve your other {max(remaining_after, 0)} slots."))
        elif need_role > 0 or need_unc:
            label = 'GOOD VALUE'
            reasons.append(('yes', self._need_text(need_role, need_unc, have, lim)))
            reasons.append(('info', f"{pool_left} more {lim['label'] if lim else 'players'} still to come, so you can be selective."))
        else:
            label = 'BUY ONLY AT BASE'
            if lim:
                reasons.append(('info', f"Your {lim['label']} already meet the minimum ({have} held, minimum {lim['min']}, maximum {lim['max']})."))

        if label != 'SKIP' and remaining_after > 0:
            per = (wallet - median) / remaining_after
            reasons.append(('yes' if per >= FLOOR * 3 else 'no',
                            f"At the likely price you would have {rupees(wallet - median)} left for {remaining_after} slots ({rupees(per)} each)."))

        if label == 'BUY ONLY AT BASE':
            max_safe = min(hard_ceiling, base * CHEAP_MULTIPLE)
        elif cap is not None:
            max_safe = min(hard_ceiling, cap)
        else:
            max_safe = hard_ceiling
        titles = {
            'MUST BUY': 'Recommended: do not let him go', 'GOOD VALUE': 'Recommended',
            'STRETCH': 'Needed, but cap your bid', 'BUY ONLY AT BASE': 'Only worth it near base price',
            'SKIP': 'Not recommended',
        }
        tones = {'MUST BUY': 'must', 'GOOD VALUE': 'good', 'STRETCH': 'stretch', 'BUY ONLY AT BASE': 'base', 'SKIP': 'skip'}
        return {
            'label': label, 'tone': tones[label], 'title': titles[label],
            'reasons': [{'tone': t, 'text': x} for t, x in reasons],
            'max_safe_bid': int(max(0, max_safe)), 'hard_ceiling': int(max(0, hard_ceiling)),
            'wallet_after': None if label == 'SKIP' else int(wallet - median),
        }

    @staticmethod
    def _need_text(need_role, need_unc, have, lim) -> str:
        if need_role > 0:
            return f"Needed: you hold {have} of a minimum {lim['min']} {lim['label']}."
        return f"Needed: you are short of the {Config.MIN_UNCAPPED_PLAYERS} uncapped players you must buy."
