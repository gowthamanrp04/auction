import unittest

from config import Config
from models.player import Player, type_key, is_overseas, is_uncapped
from repositories.purchase_repository import PurchaseRepository
from services import price_model as pm
from services.auction_service import AuctionService
from services.cache import StateCache
from services.suggestion_service import SuggestionService
from tests.fakes import World, FakePurchaseRepo, FakeTeamRepo, FakePlayerRepo

UNCAPPED_SPELLINGS = ['UN CAPPED', 'Un Capped', 'un-capped', 'Un_Capped', 'UNCAPPED', 'uncapped', ' Uncapped ']


class TypeMatchingTests(unittest.TestCase):
    def test_every_spelling_of_uncapped_matches(self):
        for t in UNCAPPED_SPELLINGS:
            self.assertTrue(is_uncapped(t), t)
            self.assertFalse(is_overseas(t), t)

    def test_capped_is_not_uncapped(self):
        for t in ['CAPPED', 'Capped', 'capped', '', None]:
            self.assertFalse(is_uncapped(t), t)

    def test_overseas_spellings(self):
        for t in ['OVERSEAS', 'Overseas', 'over seas']:
            self.assertTrue(is_overseas(t), t)

    def test_key(self):
        self.assertEqual(type_key('UN CAPPED'), 'uncapped')


class WhereItMattersTests(unittest.TestCase):
    def test_squad_counts_treat_un_capped_as_uncapped(self):
        rows = [{'category': 'Batter', 'type': 'UN CAPPED'}, {'category': 'Bowler', 'type': 'UNCAPPED'},
                {'category': 'Bowler', 'type': 'CAPPED'}, {'category': 'Bowler', 'type': 'OVERSEAS'}]
        self.assertEqual(PurchaseRepository.count_rows(rows)['uncapped'], 2)

    def test_price_model_sees_the_uncapped_feature(self):
        spaced = pm.features('Batter', 'UN CAPPED', 2_000_000)
        joined = pm.features('Batter', 'UNCAPPED', 2_000_000)
        capped = pm.features('Batter', 'CAPPED', 2_000_000)
        self.assertEqual(spaced, joined)
        self.assertEqual(spaced[2], 1.0)
        self.assertEqual(capped[2], 0.0)

    def test_the_minimum_uncapped_rule_counts_them(self):
        """A team that must still buy uncapped players cannot spend its last slots on anyone else."""
        world = World(n_teams=2, n_players=60, n_sales=0)
        for p in world.players.values():
            p.type = 'UN CAPPED' if p.id % 2 else 'CAPPED'
        cache = StateCache(ttl=60)
        purchases, teams, players = FakePurchaseRepo(world), FakeTeamRepo(world), FakePlayerRepo(world)
        auction = AuctionService(players, teams, purchases, cache=cache)
        suggestions = SuggestionService(auction, purchases, players, teams, cache=cache)
        auction.current_player = next(p for p in world.players.values() if p.type == 'UN CAPPED')
        out = suggestions.get_suggestion('T0')
        self.assertTrue(out['player']['uncapped'])
        self.assertFalse(out['player']['overseas'])
        # buy one: the team's uncapped count must go to 1
        ok, err = auction.purchase_player(auction.current_player.id, 'T0', int(auction.current_player.base_price))
        self.assertTrue(ok, err)
        self.assertEqual(suggestions.get_suggestion('T0')['squad']['uncapped']['count'], 1)
        analytics = auction.get_team_analytics('T0')
        self.assertTrue(all(p['uncapped'] for p in analytics['purchases']))


if __name__ == '__main__':
    unittest.main()
