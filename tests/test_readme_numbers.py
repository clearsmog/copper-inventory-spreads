"""The README's headline numbers are rebuilt from output/results.json and looked up in the
README text, so a rerun that changes the results fails until the README is updated.
Skipped when output/results.json has not been built."""
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
RES = ROOT / "output" / "results.json"
pytestmark = pytest.mark.skipif(not RES.exists(), reason="run scripts/analysis.py first")
MINUS = "−"


def n(x, d=2):
    return f"{x:.{d}f}".replace("-", MINUS)


def usd(x):
    return ("+" if x >= 0 else MINUS) + f"${abs(x):,.0f}/t"


def phrases():
    r = json.loads(RES.read_text())
    cu, al, g = r["cu"], r["al"], r["cu"]["global"]
    sh = cu["shock"][0]
    lt = cu["latest"]
    p = cu["periods"]
    return [
        f"R² **{n(cu['fits']['log']['r2'])}** ({cu['sample']['months']} months)",
        f"R² **{n(cu['oos']['log']['oos_r2'])}** against the historical mean from {cu['oos']['log']['first'][:4]}",
        f"**{n(p['2008-2014']['coefs']['log_stock'], 3)}** in 2008–2014 (R² **{n(p['2008-2014']['r2'])}**)",
        f"**{n(p['2015-2020']['coefs']['log_stock'], 3)}** in 2015–2020 (R² **{n(p['2015-2020']['r2'])}**)",
        f"**{n(p['2021-2026']['coefs']['log_stock'], 3)}** in 2021–2026, not significant (t **{n(p['2021-2026']['t']['log_stock'], 1)}**, R² **{n(p['2021-2026']['r2'])}**)",
        f"R² **{n(g['lme_plus_shfe']['fit']['r2'])}** and out-of-sample R² **{n(g['lme_plus_shfe']['oos']['oos_r2'])}**",
        f"against **{n(g['lme_only_same_months']['fit']['r2'])}** and **{n(g['lme_only_same_months']['oos']['oos_r2'])}**",
        f"RMSE of **{g['lme_plus_shfe']['oos']['rmse_last']:.2%}** a year against **{g['lme_plus_shfe']['oos']['rmse_model']:.2%}**",
        f"R² **{n(al['fits']['log']['r2'])}** in sample, **{n(al['oos']['log']['oos_r2'])}** out of sample",
        f"(**{n(al['periods']['2021-2026']['coefs']['log_stock'], 3)}**, t **{n(al['periods']['2021-2026']['t']['log_stock'], 1)}**)",
        f"LME **{lt['stock'] / 1e3:,.1f} kt**, SHFE **{lt['shfe_stock'] / 1e3:,.1f} kt**. Cash-3M **{n(lt['spread_usd'], 1)}**",
        f"at **{n(sh['fitted_spread_now_usd'], 0)}** USD/t",
        f"**{usd(g['residual_usd']['mean_2015_2024'])}** over 2015–2024 and **{usd(g['residual_usd']['mean_2025_2026'])}** over 2025–2026",
        f"**{usd(g['residual_usd']['last'])}** in Nov 2026 (residual s.d. **${g['residual_usd']['sd']:,.0f}/t**)",
        f"about **${sh['spread_change_per_100kt_draw_usd']:,.0f}/t**",
        f"**{sh['stock_at_flat'] / 1e3:,.0f} kt** of LME + SHFE stock, a draw of **{sh['draw_to_flat'] / 1e3:,.0f} kt**",
        f"about {lt['days_of_world_use']:.1f} days of 2025 world",
    ]


@pytest.mark.parametrize("phrase", phrases() if RES.exists() else [])
def test_readme_quotes_current_results(phrase):
    readme = " ".join((ROOT / "README.md").read_text().split())
    assert phrase in readme
