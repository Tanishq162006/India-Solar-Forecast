import numpy as np, pandas as pd, pytest
from isf import ART
from isf.paths import N, Process, crps, scores, simulate, tree_inv, tree_z

H = list(range(6, 19))


def fake(days=120, phi=.8, seed=1):
    rng = np.random.default_rng(seed); rows = []
    for d in pd.date_range("2024-07-01", periods=days):
        z = [rng.standard_normal()]
        for _ in H[1:]: z.append(phi * z[-1] + np.sqrt(1 - phi ** 2) * rng.standard_normal())
        w = 30000 * np.sin((np.array(H) - 5) / 14 * np.pi); mu = w * 1.0
        rows.append(pd.DataFrame(dict(target_date=d, hour=H, mu=mu, w=w, y=mu + w * .1 * np.array(z), eligible=True, w8_tcdc_mean=rng.uniform(0, 100), cap=1e9, **{f"q{j}": mu + w * .1 * q for j, q in enumerate((-1.2816, -.8416, -.4307, 0, 1.2816))})))
    return pd.concat(rows, ignore_index=True)


def test_process_recovers_known_link_and_spread():
    P = Process(fake(400), H)
    assert abs(P.phi - .8) < .03 and np.allclose(P.s * P.k, .1, atol=.02) and abs(P.g) < .002


def test_only_errors_known_at_issue_time_are_used():
    """Changing the actuals of T-1 and T must not change anything simulated for T."""
    D = fake(); P = Process(D, H); T = D.target_date.max(); E = D.copy(); late = E.target_date >= T - pd.Timedelta(days=1); E.loc[late, "y"] *= 3
    a, b = simulate(P, D, [T], 5), simulate(P, E, [T], 5)
    assert all(np.array_equal(a[k], b[k]) for k in a)
    E.loc[E.target_date == T - pd.Timedelta(days=2), "y"] *= 3
    assert not np.array_equal(a["ou_adaptive"], simulate(P, E, [T], 5)["ou_adaptive"])


def test_shared_marginals_and_bounds():
    D = fake(); D["cap"] = D.mu * 1.1; P = Process(D, H); S = simulate(P, D, [D.target_date.max()], 3)
    assert all(v.shape == (1, N, 13) and v.min() >= 0 for v in S.values()) and S["ou"].max() <= D.mu.max() * 1.1 + 1e-6
    assert np.allclose(S["ou"][0].std(0), S["independent"][0].std(0), rtol=.1)          # same spread each hour
    assert S["ou"][0].mean(1).std() > 1.5 * S["independent"][0].mean(1).std()            # linked errors widen the daily average


def test_scores():
    x = np.random.default_rng(0).normal(size=4000); assert abs(crps(x, 0.) - .2337) < .01 and crps(np.full(10, 3.), 5.) == 2
    X = np.full((1, 50, 13), 7.); r = scores(X, np.full((1, 13), 7.)).iloc[0]; assert r.energy == 0 and r.variogram == 0 and r.mean_crps == 0


def test_tree_distribution_round_trip():
    q = np.tile([10., 20., 30., 40., 80.], (13, 1)); z = np.linspace(-1.2, 1.2, 13)
    assert np.allclose(tree_z(tree_inv(z[None], q)[0], q), z, atol=1e-3)


@pytest.mark.skipif(not (ART / "tables/paths_scores.csv").exists(), reason="paths step not run")
def test_selection_uses_validation_only():
    T = pd.read_csv(ART / "tables/paths_scores.csv"); v = T[T.period == "valid"].set_index("model").energy
    if v.ou_regime >= min(v.ou, v.ou_adaptive): v = v.drop("ou_regime")
    assert set(T[T.selected].model) == {v.idxmin()}
