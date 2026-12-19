"""In-memory stand-ins for the repositories, counting every call so tests can check how often the database is hit."""
import random
from collections import Counter

from models.player import Player
from models.team import Team
from repositories.purchase_repository import PurchaseRepository

CATEGORIES = ['Batter', 'Bowler', 'All-rounder', 'Wicketkeeper']
TYPES = ['CAPPED', 'UNCAPPED', 'OVERSEAS']


class World:
    def __init__(self, n_teams=6, n_players=120, n_sales=50, seed=3):
        rnd = random.Random(seed)
        self.calls = Counter()
        self.teams = {f'T{i}': 1_000_000_000 for i in range(n_teams)}
        self.players = {}
        for i in range(1, n_players + 1):
            self.players[i] = Player(id=i, player_name=f'P{i}', category=rnd.choice(CATEGORIES), type=rnd.choice(TYPES),
                                     base_price=rnd.choice([2_000_000, 5_000_000, 10_000_000, 20_000_000]),
                                     status='available')
        self.purchases = []   # dicts: player_id, team_name, amount
        for pid in range(1, n_sales + 1):
            team = rnd.choice(list(self.teams))
            amount = int(self.players[pid].base_price * rnd.uniform(1, 6))
            self.sell(pid, team, amount)

    def sell(self, pid, team, amount):
        self.purchases.append({'player_id': pid, 'team_name': team, 'amount': amount})
        self.players[pid].status = 'sold'
        self.teams[team] -= amount

    def rows(self, team=None):
        out = []
        for pr in self.purchases:
            if team is not None and pr['team_name'] != team:
                continue
            p = self.players[pr['player_id']]
            out.append({'category': p.category, 'type': p.type, 'base_price': p.base_price,
                        'amount': pr['amount'], 'team_name': pr['team_name']})
        return out

    def db_calls(self):
        return sum(self.calls.values())


def counted(fn):
    def wrapper(self, *a, **kw):
        self.world.calls[fn.__name__] += 1
        return fn(self, *a, **kw)
    wrapper.__name__ = fn.__name__
    return wrapper


class FakePurchaseRepo:
    count_rows = staticmethod(PurchaseRepository.count_rows)

    def __init__(self, world):
        self.world = world

    @counted
    def get_training_rows(self):
        return self.world.rows()

    @counted
    def get_all_team_counts(self):
        by_team = {}
        for r in self.world.rows():
            by_team.setdefault(r['team_name'], []).append(r)
        return {t: {'total': len(rs), 'counts': self.count_rows(rs)} for t, rs in by_team.items()}

    @counted
    def get_category_counts(self, team):
        return self.count_rows(self.world.rows(team))

    @counted
    def count_by_team(self, team):
        return len(self.world.rows(team))

    @counted
    def get_analytics_rows(self, team):
        out = []
        for i, pr in enumerate(self.world.purchases):
            if pr['team_name'] != team:
                continue
            p = self.world.players[pr['player_id']]
            out.append({'player_name': p.player_name, 'category': p.category, 'type': p.type,
                        'base_price': p.base_price, 'amount': pr['amount'], 'purchased_at': None})
        return out

    @counted
    def get_team_totals(self):
        out = []
        for team in self.world.teams:
            rows = self.world.rows(team)
            out.append({'team_name': team, 'spent': sum(r['amount'] for r in rows), 'players': len(rows),
                        'premium': sum(r['amount'] / r['base_price'] for r in rows) / len(rows) if rows else 0})
        return out

    @counted
    def create(self, purchase):
        self.world.sell(purchase.player_id, purchase.team_name, purchase.amount)


class FakeTeamRepo:
    def __init__(self, world):
        self.world = world

    @counted
    def get_all(self):
        return [Team(id=i, name=n, wallet=w, role='user') for i, (n, w) in enumerate(self.world.teams.items())]

    @counted
    def get_all_wallets(self):
        return dict(self.world.teams)

    @counted
    def get_wallet_balance(self, name):
        return self.world.teams.get(name, 0)

    @counted
    def update_wallet(self, name, amount):
        pass   # the fake purchase repo already moved the money

    @counted
    def update_wallet_absolute(self, name, wallet):
        self.world.teams[name] = wallet


class FakePlayerRepo:
    def __init__(self, world):
        self.world = world

    @counted
    def get_id_categories(self, status):
        return [{'id': p.id, 'category': p.category} for p in self.world.players.values() if p.status == status]

    @counted
    def get_by_status(self, status):
        return [p for p in self.world.players.values() if p.status == status]

    @counted
    def get_by_id(self, pid):
        return self.world.players.get(pid)

    @counted
    def update_status(self, pid, status):
        self.world.players[pid].status = status
