from dmsim.discovery.rebuild_supply import _effects, supply_kind


class _C:
    def __init__(self, ab):
        self.abilities = ab


def test_supply_kind_counts_nested_mill_and_draw():
    ab = [{"effect": [{"op": "may", "then": [{"op": "move", "select": {"zone": "deck", "owner": "you", "from_top": 2}, "to": "graveyard"}]},
                      {"op": "draw", "n": 1}]}]
    c = supply_kind(_C(ab))
    assert c["mill"] == 2 and c["draw"] == 1
    assert len(list(_effects(ab))) == 3
