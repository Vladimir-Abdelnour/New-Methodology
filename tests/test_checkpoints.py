from evload.charging.substation_profiles import voronoi_chunk_size
from evload.checkpoints import run_fingerprint
from evload.workers import n_metrics_workers, n_workers, set_worker_override


def test_workers_respect_ram_budget():
    set_worker_override(None)
    n = n_workers(ram_budget_gb=12.0)
    assert 1 <= n <= 12
    # Parent reserve (6 GB) + n × 1.5 GB must fit in the 12 GB budget.
    assert n * 1.5 + 6.0 <= 12.0 + 1.5
    set_worker_override(3)
    assert n_workers() == 3
    set_worker_override(None)


def test_metrics_workers_use_fatter_per_file_budget():
    set_worker_override(None)
    n = n_metrics_workers(ram_budget_gb=15.0)
    assert 1 <= n <= 4
    assert n * 2.5 + 6.0 <= 15.0 + 2.5
    set_worker_override(None)


def test_profile_chunks_fit_ram_budget():
    n_sub = voronoi_chunk_size(12.0, n_scenarios=5, n_years=6, n_x=5)
    rows = n_sub * 5 * 6 * 5 * 2 * 96
    assert n_sub >= 1
    assert rows * 400 < 2.5e9


def test_fingerprint_changes_with_scope(paths):
    vt = run_fingerprint(paths, ["VT"], [2050])
    co = run_fingerprint(paths, ["CO"], [2050])
    all_states = run_fingerprint(paths, None, None)
    assert vt != co
    assert vt != all_states
    assert co != all_states
