import math
import unittest

from config import Config
from services import price_model as pm
from services.auction_service import AuctionService
from services.cache import StateCache
from services.suggestion_service import SuggestionService
from services.team_service import TeamService
from tests.fakes import World, FakePurchaseRepo, FakeTeamRepo, FakePlayerRepo


def build(world):
    cache = StateCache(ttl=60)
    purchases, teams, players = FakePurchaseRepo(world), FakeTeamRepo(world), FakePlayerRepo(world)
    auction = AuctionService(players, teams, purchases, cache=cache)
    suggestions = SuggestionService(auction, purchases, players, teams, cache=cache)
    team_service = TeamService(teams, purchases, cache=cache)
    auction.select_next_player()
    return auction, suggestions, team_service, cache


def reference_demand(svc, world, team_name, player, role, est, pool_left):
    """The original algorithm: ask the database about every other team, one team at a time."""
    others = [t for t in svc.team_repo.get_all() if t.name != team_name]
    can_buy = keen = 0
    for t in others:
        total = svc.purchase_repo.count_by_team(t.name)
        if total >= Config.MAX_SQUAD_SIZE:
            continue
        pos = svc._position(svc.purchase_repo.get_category_counts(t.name), total, int(t.wallet), player, role)
        legal = (not pos['role_full'] and not pos['overseas_full']
                 and pos['still_needed'] <= pos['remaining_after'] and pos['hard_ceiling'] >= est['median'])
        if not legal:
            continue
        can_buy += 1
        if pos['need_role'] > 0 or pos['need_unc']:
            keen += 1
    return can_buy, keen, len(others)


class SuggestionCacheTests(unittest.TestCase):
    def test_database_use_does_not_grow_with_the_number_of_teams(self):
        used = {}
        for n in (4, 24):
            world = World(n_teams=n)
            _, suggestions, _, _ = build(world)
            world.calls.clear()
            for team in world.teams:
                suggestions.get_suggestion(team)
            used[n] = world.db_calls()
        self.assertEqual(used[4], used[24])
        self.assertLessEqual(used[24], 6)   # model, status (accuracy skipped: no prediction repo), teams x2, pools x2

    def test_a_second_request_touches_no_data_at_all(self):
        world = World()
        _, suggestions, _, _ = build(world)
        suggestions.get_suggestion('T0')
        world.calls.clear()
        suggestions.get_suggestion('T1')
        suggestions.get_suggestion('T2')
        self.assertEqual(world.db_calls(), 0)

    def test_the_what_if_check_still_validates_against_live_data(self):
        """Only the legality check reads the database (wallet and squad of the asking team); the rest is shared."""
        world = World()
        _, suggestions, _, _ = build(world)
        suggestions.get_suggestion('T0')
        world.calls.clear()
        suggestions.scenario('T2', 30_000_000)
        self.assertEqual(set(world.calls), {'get_wallet_balance', 'get_category_counts', 'count_by_team'})
        self.assertEqual(world.db_calls(), 3)

    def test_demand_matches_the_original_per_team_algorithm(self):
        for seed in range(8):
            world = World(n_teams=8, n_sales=20 + seed * 8, seed=seed)
            auction, suggestions, _, _ = build(world)
            for _ in range(6):
                player = auction.get_current_player()
                if not player:
                    break
                role = pm.role_of(player.category)
                est = pm.predict(pm.fit(world.rows()), player.category, player.type, int(player.base_price))
                for team in world.teams:
                    got = suggestions.get_suggestion(team)['demand']
                    pool_left = got['pool_left']
                    can_buy, keen, others = reference_demand(suggestions, world, team, player, role, est, pool_left)
                    self.assertEqual((got['can_buy'], got['keen'], got['others']), (can_buy, keen, others),
                                     f'seed {seed}, team {team}, player {player.id}')
                auction.select_next_player()

    def test_a_sale_refreshes_wallets_counts_and_the_model(self):
        world = World(n_sales=30)
        auction, suggestions, teams, _ = build(world)
        player = auction.get_current_player()
        before = suggestions.get_suggestion('T0')
        wallets_before = teams.get_all_wallets()
        sold_for = max(int(player.base_price), 25_000_000)
        ok, err = auction.purchase_player(player.id, 'T0', sold_for)
        self.assertTrue(ok, err)
        after = suggestions.get_suggestion('T0')
        self.assertEqual(after['wallet'], before['wallet'] - sold_for)
        self.assertEqual(teams.get_all_wallets()['T0'], wallets_before['T0'] - sold_for)
        self.assertEqual(after['model']['sales'], before['model']['sales'] + 1)
        squad_total = sum(v['count'] for k, v in after['squad'].items() if k in ('wicket_keeper', 'batsman', 'allrounder', 'bowler'))
        self.assertEqual(squad_total, sum(v['count'] for k, v in before['squad'].items() if k in ('wicket_keeper', 'batsman', 'allrounder', 'bowler')) + 1)

    def test_a_skip_refreshes_who_is_left(self):
        world = World(n_sales=10)
        auction, suggestions, _, _ = build(world)
        before = suggestions.get_suggestion('T0')['player']['pool_left']
        auction.skip_player()   # the old player becomes "unsold"; the next one is on stage
        player = auction.get_current_player()
        role = pm.role_of(player.category)
        expected = sum(1 for p in world.players.values()
                       if p.status == 'available' and p.id != player.id and pm.role_of(p.category) == role)
        self.assertEqual(suggestions.get_suggestion('T0')['player']['pool_left'], expected)
        self.assertIsNotNone(before)

    def test_purchase_validation_never_trusts_the_cache(self):
        """A stale snapshot must not let a team overspend: the sale itself reads the live wallet."""
        world = World(n_sales=10)
        auction, suggestions, teams, _ = build(world)
        suggestions.get_suggestion('T0')
        teams.get_all_wallets()
        world.teams['T0'] = 1_000_000   # changed behind the cache's back
        player = auction.get_current_player()
        ok, err = auction.purchase_player(player.id, 'T0', int(player.base_price) + 5_000_000)
        self.assertFalse(ok)
        self.assertEqual(err, 'Insufficient funds')


class WalletCacheTests(unittest.TestCase):
    def test_wallets_are_read_once_until_something_changes(self):
        world = World()
        _, _, teams, _ = build(world)
        world.calls.clear()
        for _ in range(12):   # twelve sockets connect
            teams.get_all_wallets()
        self.assertEqual(world.calls['get_all_wallets'], 1)

    def test_editing_a_wallet_is_visible_immediately(self):
        world = World()
        _, _, teams, _ = build(world)
        teams.get_all_wallets()
        teams.set_wallet('T1', 123)
        self.assertEqual(teams.get_all_wallets()['T1'], 123)

    def test_callers_get_their_own_copy(self):
        world = World()
        _, _, teams, _ = build(world)
        teams.get_all_wallets()['T0'] = -1
        self.assertNotEqual(teams.get_all_wallets()['T0'], -1)


if __name__ == '__main__':
    unittest.main()
