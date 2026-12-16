def test_rebuild_stops_when_time_is_up():
    from dmsim.discovery import rebuild as RB
    out = RB.run_rebuild(None, ["x", "y"], {"d": ["T001"]}, left=lambda: 0, save=False, log=lambda *a: None)
    assert out["stopped_by_time"] and out["rows"] == []
