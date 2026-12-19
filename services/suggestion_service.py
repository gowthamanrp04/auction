import math
from typing import Dict, List, Optional, Tuple
from config import Config
from services import price_model as pm
from services.cache import state_cache

FLOOR = 2000000          # assumed base price (20 L) of players a team still has to buy
STRETCH_SHARE = 0.4      # a likely price above this share of the wallet is "a stretch"
CHEAP_MULTIPLE = 1.5     # when a role is already covered, only bid up to this multiple of base
MUST_BUY_ROOM = 1.25     # for a player you cannot afford to miss, allow bidding this far above the likely range
LEVELS = ['low', 'medium', 'high']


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
    anonymous aggregates (the price model, counts of rival teams, similar sales without names).
    """

    def __init__(self, auction_service, purchase_repo, player_repo, team_repo, prediction_repo=None, cache=None):
        self.cache = cache if cache is not None else state_cache
        self.auction = auction_service
        self.purchase_repo = purchase_repo
        self.player_repo = player_repo
        self.team_repo = team_repo
        self.prediction_repo = prediction_repo

    # ------------------------------------------------------------------ public

    def get_suggestion(self, team_name: str) -> Dict:
        ctx = self._context(team_name, with_status=True)
        out = {
            'team': team_name, 'wallet': ctx['wallet'], 'open_slots': ctx['open_slots'],
            'model': ctx['model_status'], 'squad': self.auction.get_squad_balance(team_name, ctx['counts']),
            'player': None, 'estimate': None, 'verdict': None, 'demand': None, 'similar': [],
        }
        player = ctx['player']
        if not player:
            return out
        est = ctx['est']
        out['player'] = ctx['player_info']
        out['estimate'] = {
            'median': int(est['median']), 'low': int(est['low']), 'high': int(est['high']),
            'mu': est['mu'], 'sd': est['sd'], 'base_price': int(player.base_price),
            'premium': math.exp(est['mu']),
            'drivers': pm.drivers(ctx['model'], player.category, player.type, int(player.base_price)),
        }
        out['verdict'] = ctx['verdict']
        out['demand'] = ctx['demand']
        out['similar'] = self._similar(ctx['rows'], player)
        return out

    def scenario(self, team_name: str, bid: int) -> Optional[Dict]:
        """'If I win him at this price': what it does to the wallet and squad. Private to the asking team."""
        ctx = self._context(team_name, with_status=False)
        player = ctx['player']
        if not player:
            return None
        est, v, pos = ctx['est'], ctx['verdict'], ctx['pos']
        legal, error = self.auction.validate_purchase(player, team_name, bid)

        wallet_after = ctx['wallet'] - bid
        slots_after = ctx['open_slots'] - 1
        still_needed = pos['still_needed']
        reachable = slots_after >= still_needed and wallet_after >= still_needed * FLOOR
        role_rows = []
        limits = self.auction.role_limits()
        counts_after = pos['after']
        for key, lim in limits.items():
            c = counts_after.get(key, 0)
            role_rows.append({'label': lim['label'], 'count': c, 'min': lim['min'], 'max': lim['max'],
                              'short': c < lim['min'], 'over': c > lim['max']})
        c = counts_after.get('uncapped', 0)
        role_rows.append({'label': 'uncapped', 'count': c, 'min': Config.MIN_UNCAPPED_PLAYERS, 'max': None,
                          'short': c < Config.MIN_UNCAPPED_PLAYERS, 'over': False})
        c = counts_after.get('overseas', 0) + (1 if pos['overseas'] else 0)
        role_rows.append({'label': 'overseas', 'count': c, 'min': 0, 'max': Config.MAX_OVERSEAS_PLAYERS,
                          'short': False, 'over': c > Config.MAX_OVERSEAS_PLAYERS})

        base = int(player.base_price)
        z = (math.log(max(bid, 1) / base) - est['mu']) / est['sd']
        return {
            'bid': bid, 'legal': legal, 'error': error,
            'premium': bid / base, 'share_of_wallet': bid / ctx['wallet'] if ctx['wallet'] else 1,
            'wallet_after': wallet_after, 'slots_after': slots_after,
            'per_slot_after': wallet_after / slots_after if slots_after > 0 else 0,
            'still_needed': still_needed, 'minimums_reachable': reachable,
            'chance_under': pm.normal_cdf(z),
            'risk': self._risk(est, bid, base),
            'within_recommended': bid <= v['recommended_max_bid'],
            'recommended_max_bid': v['recommended_max_bid'], 'squad_limit': v['hard_ceiling'],
            'after': role_rows,
        }

    def record_prediction(self, player) -> None:
        """Save what the model expects for this player, just before he is sold, so accuracy can be tracked."""
        if not self.prediction_repo or not player:
            return
        model = self._model()['model']
        est = pm.predict(model, player.category, player.type, int(player.base_price))
        self.prediction_repo.save(player.id, model['n'], est)

    # ----------------------------------------------------------------- internals
    # Shared snapshots. Each is built once after a sale and reused by every team's request until the next
    # sale, skip or wallet change (see services/cache.py). Treat what they return as read-only.

    def _model(self) -> Dict:
        def build():
            rows = self.purchase_repo.get_training_rows()
            return {'rows': rows, 'model': pm.fit(rows)}
        return self.cache.get('suggest:model', build)

    def _model_status_shared(self) -> Dict:
        def build():
            m = self._model()
            return self._model_status(m['rows'], m['model'])
        return self.cache.get('suggest:status', build)

    def _teams(self) -> List[Dict]:
        """Every team's wallet, squad size and role/type counts, from two queries in total."""
        def build():
            per_team = self.purchase_repo.get_all_team_counts()
            empty = self.purchase_repo.count_rows([])
            out = []
            for t in self.team_repo.get_all():
                have = per_team.get(t.name)
                out.append({'name': t.name, 'wallet': int(t.wallet),
                            'total': have['total'] if have else 0,
                            'counts': have['counts'] if have else empty})
            return out
        return self.cache.get('suggest:teams', build)

    def _waiting(self) -> Dict[str, List[Dict]]:
        """Ids and roles of the players not yet sold: the first-round pool and the unsold (second-chance) pool."""
        def build():
            return {status: [{'id': r['id'], 'role': pm.role_of(r['category'])}
                             for r in self.player_repo.get_id_categories(status)]
                    for status in ('available', 'unsold')}
        return self.cache.get('suggest:waiting', build)

    def _context(self, team_name: str, with_status: bool) -> Dict:
        m = self._model()
        rows, model = m['rows'], m['model']
        me = next((t for t in self._teams() if t['name'] == team_name), None)
        if me:
            wallet, total, counts = me['wallet'], me['total'], me['counts']
        else:   # not in the snapshot (for instance a team created a moment ago): ask directly
            wallet = int(self.team_repo.get_wallet_balance(team_name))
            total = self.purchase_repo.count_by_team(team_name)
            counts = self.purchase_repo.get_category_counts(team_name)
        ctx = {
            'rows': rows, 'model': model, 'wallet': wallet, 'total': total, 'counts': counts,
            'open_slots': max(0, Config.MAX_SQUAD_SIZE - total),
            'player': self.auction.get_current_player(),
            'model_status': self._model_status_shared() if with_status else None,
        }
        player = ctx['player']
        if not player:
            return ctx

        role = pm.role_of(player.category)
        # Players still to come. Once the first round is over the auction replays the unsold players,
        # so in that round the unsold pool is what is left, not the (now empty) available pool.
        pools = self._waiting()
        waiting = [p for p in pools['available'] if p['id'] != player.id]
        if not waiting:
            waiting = [p for p in pools['unsold'] if p['id'] != player.id]
        pool_left = sum(1 for p in waiting if p['role'] == role)
        p_type = (player.type or '').lower()
        ctx['player_info'] = {
            'id': player.id, 'name': player.player_name, 'category': player.category, 'type': player.type,
            'role': role, 'base_price': int(player.base_price),
            'overseas': 'overseas' in p_type, 'uncapped': 'uncapped' in p_type, 'pool_left': pool_left,
        }
        est = pm.predict(model, player.category, player.type, int(player.base_price))
        ctx['est'] = est
        pos = self._position(counts, total, wallet, player, role)
        ctx['pos'] = pos
        demand = self._demand(team_name, player, role, est, pool_left)
        ctx['demand'] = demand
        ctx['verdict'] = self._advise(player, role, est, wallet, pos, pool_left, demand)
        return ctx

    def _position(self, counts: Dict, total: int, wallet: int, player, role: Optional[str]) -> Dict:
        """One team's situation if it were to buy this player: what it may do, what it still needs, what it can spend."""
        limits = self.auction.role_limits()
        p_type = (player.type or '').lower()
        uncapped = 'uncapped' in p_type
        overseas = 'overseas' in p_type
        open_slots = Config.MAX_SQUAD_SIZE - total
        lim = limits.get(role) if role else None
        have = counts.get(role, 0) if role else 0

        after = dict(counts)
        if role:
            after[role] = after.get(role, 0) + 1
        if uncapped:
            after['uncapped'] = after.get('uncapped', 0) + 1
        role_def = sum(max(0, l['min'] - after.get(r, 0)) for r, l in limits.items())
        unc_def = max(0, Config.MIN_UNCAPPED_PLAYERS - after.get('uncapped', 0))
        still_needed = max(role_def, unc_def)

        return {
            'lim': lim, 'have': have, 'open_slots': open_slots, 'uncapped': uncapped, 'overseas': overseas,
            'need_role': max(0, lim['min'] - have) if lim else 0,
            'need_unc': uncapped and counts.get('uncapped', 0) < Config.MIN_UNCAPPED_PLAYERS,
            'role_full': bool(lim and have >= lim['max']),
            'overseas_full': overseas and counts.get('overseas', 0) >= Config.MAX_OVERSEAS_PLAYERS,
            'still_needed': still_needed, 'remaining_after': open_slots - 1,
            'hard_ceiling': wallet - still_needed * FLOOR, 'after': after,
        }

    def _demand(self, team_name: str, player, role: Optional[str], est: Dict, pool_left: int) -> Dict:
        """How many OTHER teams could and would want him. Counts only: no names, no wallets."""
        others = [t for t in self._teams() if t['name'] != team_name]
        can_buy = keen = 0
        for t in others:
            if t['total'] >= Config.MAX_SQUAD_SIZE:
                continue
            pos = self._position(t['counts'], t['total'], t['wallet'], player, role)
            legal = (not pos['role_full'] and not pos['overseas_full']
                     and pos['still_needed'] <= pos['remaining_after']
                     and pos['hard_ceiling'] >= est['median'])
            if not legal:
                continue
            can_buy += 1
            if pos['need_role'] > 0 or pos['need_unc']:
                keen += 1
        level = 'high' if keen > pool_left else 'medium' if keen >= 1 else 'low'
        label = (self.auction.role_limits().get(role) or {}).get('label', 'players')
        if not others:
            text = 'There are no other teams yet.'
        else:
            text = (f"{can_buy} of {len(others)} other teams can afford him at the likely price, and {keen} of them "
                    f"still need {label}. {pool_left} more {label} are still to come.")
        return {'others': len(others), 'can_buy': can_buy, 'keen': keen, 'pool_left': pool_left, 'level': level, 'text': text}

    @staticmethod
    def _risk(est: Dict, bid: int, base: int) -> Dict:
        """Is this bid above what similar players fetch? Judged against the model's own spread."""
        z = (math.log(max(bid, 1) / base) - est['mu']) / est['sd']
        p_under = pm.normal_cdf(z)
        if bid <= est['median']:
            level, text = 'none', 'At or below the typical price for a player like this.'
        elif z <= 0.674:
            level, text = 'low', 'A little above the typical price.'
        elif bid <= est['high']:
            level, text = 'elevated', f"About {round(p_under * 100)}% of similar sales go for less. You would be paying more than most."
        else:
            level, text = 'high', f"Above the 90th percentile: about {round(p_under * 100)}% of similar sales go for less. This is likely overpaying."
        return {'level': level, 'text': text, 'ratio': bid / est['median'] if est['median'] else 0}

    def _model_status(self, rows: List[Dict], model: Dict) -> Dict:
        acc = self._accuracy()
        sales = model['n']
        level = LEVELS.index(pm.confidence(sales))
        reason = f"{sales} sales learned"
        if acc and acc['n'] >= 8:
            if acc['typical_miss'] > 0.5 or acc['in_range'] < 0.6:
                level = max(0, level - 1)
                reason += ', lowered because recent predictions missed by more than expected'
            else:
                reason += ', and the live prediction record is within tolerance'
        miss = acc['typical_miss'] if acc and acc['n'] >= 5 else pm.typical_miss(rows)
        return {
            'sales': sales, 'confidence': LEVELS[level], 'confidence_reason': reason,
            'typical_miss': miss, 'miss_source': 'live record' if acc and acc['n'] >= 5 else 'backtest',
            'spread': math.exp(pm.Z80 * model['sd']), 'unusual_sales': model.get('outliers', 0),
            'accuracy': acc,
        }

    def _accuracy(self) -> Optional[Dict]:
        """How the model's predictions compared with the real prices, for sales that have happened."""
        if not self.prediction_repo:
            return None
        rows = [r for r in self.prediction_repo.get_scored() if r['amount']]
        if not rows:
            return None
        errs = sorted(abs(r['median'] - r['amount']) / r['amount'] for r in rows)
        signed = sorted((r['median'] - r['amount']) / r['amount'] for r in rows)
        return {
            'n': len(rows),
            'typical_miss': errs[len(errs) // 2],
            'in_range': sum(1 for r in rows if r['low'] <= r['amount'] <= r['high']) / len(rows),
            'bias': signed[len(signed) // 2],   # above 0 = the model has been too high
        }

    def _similar(self, rows: List[Dict], player) -> List[Dict]:
        """Closest past sales of the same role and type. No names, no buyers."""
        role = pm.role_of(player.category)
        kind = lambda t: 'overseas' if 'overseas' in (t or '').lower() else 'uncapped' if 'uncapped' in (t or '').lower() else 'other'
        same = [r for r in rows if pm.role_of(r['category']) == role and kind(r['type']) == kind(player.type) and (r['base_price'] or 0) > 0]
        same.sort(key=lambda r: abs(math.log(int(r['base_price']) / int(player.base_price))))
        return [{
            'role': r['category'], 'type': r['type'], 'base_price': int(r['base_price']),
            'amount': int(r['amount']), 'premium': int(r['amount']) / int(r['base_price']),
        } for r in same[:4]]

    def _advise(self, player, role, est, wallet, pos, pool_left, demand) -> Dict:
        base = int(player.base_price)
        lim, have = pos['lim'], pos['have']
        need_role, need_unc = pos['need_role'], pos['need_unc']
        remaining_after, hard_ceiling = pos['remaining_after'], pos['hard_ceiling']
        median, low = est['median'], est['low']
        contested = need_role > 0 and demand['keen'] > pool_left
        reasons: List[Tuple[str, str]] = []
        label = None
        cap = None

        if pos['open_slots'] <= 0:
            label = 'SKIP'
            reasons.append(('no', f"Your squad is full ({Config.MAX_SQUAD_SIZE} players)."))
        elif pos['role_full']:
            label = 'SKIP'
            reasons.append(('no', f"You already have the maximum of {lim['max']} {lim['label']}."))
        elif pos['overseas_full']:
            label = 'SKIP'
            reasons.append(('no', f"Overseas limit reached ({Config.MAX_OVERSEAS_PLAYERS} of {Config.MAX_OVERSEAS_PLAYERS})."))
        elif pos['still_needed'] > remaining_after:
            label = 'SKIP'
            reasons.append(('no', f"Buying him would leave {remaining_after} slots but you would still need {pos['still_needed']} more for your minimums."))
        elif hard_ceiling < base:
            label = 'SKIP'
            reasons.append(('no', f"After keeping money for the players you still must buy, you cannot afford his base price of {rupees(base)}."))
        elif low > hard_ceiling:
            label = 'SKIP'
            reasons.append(('no', f"He will likely cost {rupees(low)} or more, above your safe ceiling of {rupees(hard_ceiling)}."))
        elif need_role > 0 and (pool_left <= need_role + 1 or contested):
            label = 'MUST BUY'
            reasons.append(('yes', f"Needed: you hold {have} of a minimum {lim['min']} {lim['label']}."))
            if pool_left <= need_role + 1:
                reasons.append(('no', f"Scarce: only {pool_left} more {lim['label']} left to be auctioned."))
            if contested:
                reasons.append(('no', f"Contested: {demand['keen']} other teams still need {lim['label']} and can afford him, with only {pool_left} left after him."))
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

        if label not in ('SKIP',) and demand['level'] != 'low' and not contested:
            reasons.append(('info', f"Competition: {demand['keen']} other team{'s' if demand['keen'] != 1 else ''} still need this role and can afford him."))
        if label != 'SKIP' and remaining_after > 0:
            per = (wallet - median) / remaining_after
            reasons.append(('yes' if per >= FLOOR * 3 else 'no',
                            f"At the likely price you would have {rupees(wallet - median)} left for {remaining_after} slots ({rupees(per)} each)."))

        # Recommended maximum: never above what the squad can afford, and not far above what players like this fetch.
        fair_cap = max(base, est['high'] * (MUST_BUY_ROOM if label == 'MUST BUY' else 1.0))
        if label == 'BUY ONLY AT BASE':
            fair_cap = min(fair_cap, base * CHEAP_MULTIPLE)
        if cap is not None:
            fair_cap = min(fair_cap, cap)
        recommended = min(hard_ceiling, fair_cap)

        titles = {
            'MUST BUY': 'Recommended: do not let him go', 'GOOD VALUE': 'Recommended',
            'STRETCH': 'Needed, but cap your bid', 'BUY ONLY AT BASE': 'Only worth it near base price',
            'SKIP': 'Not recommended',
        }
        tones = {'MUST BUY': 'must', 'GOOD VALUE': 'good', 'STRETCH': 'stretch', 'BUY ONLY AT BASE': 'base', 'SKIP': 'skip'}
        return {
            'label': label, 'tone': tones[label], 'title': titles[label],
            'reasons': [{'tone': t, 'text': x} for t, x in reasons],
            'recommended_max_bid': int(max(0, recommended)) if label != 'SKIP' else 0,
            'hard_ceiling': int(max(0, hard_ceiling)),
            'wallet_after': None if label == 'SKIP' else int(wallet - median),
        }

    @staticmethod
    def _need_text(need_role, need_unc, have, lim) -> str:
        if need_role > 0:
            return f"Needed: you hold {have} of a minimum {lim['min']} {lim['label']}."
        return f"Needed: you are short of the {Config.MIN_UNCAPPED_PLAYERS} uncapped players you must buy."
