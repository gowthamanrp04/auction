"""A small price model that learns from this auction's own sales.

It predicts the *premium* a player fetches over his base price:

    log(price paid / base price) = w0 + w1*overseas + w2*uncapped + w3*batsman
                                   + w4*allrounder + w5*wicketkeeper + w6*log(base price in crore)

Fitted by ridge regression, pulled towards sensible starting values. With few sales the starting
values dominate (so early advice is not wild); as sales come in, the data takes over.
Pure Python on purpose: 7 numbers to solve for, no numeric library needed.
"""
import math
from typing import Dict, List, Optional

CRORE = 10000000
Z80 = 1.2816  # 10th to 90th percentile of a normal curve

FEATURES = ['baseline', 'overseas', 'uncapped', 'batsman', 'allrounder', 'wicket_keeper', 'base_price']
# Where the model starts before it has seen any sale: a typical 3x premium, uncapped and
# all-rounders a little higher, cheaper base prices fetching a bigger multiple.
PRIOR = [math.log(3.0), 0.0, 0.30, 0.0, 0.15, 0.10, -0.25]
# How strongly each number is pulled to its starting value (about this many sales' worth)
PULL = [2.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0]
NOISE_PRIOR_SD = 0.45   # assumed spread of log-premium before the data says otherwise
NOISE_PRIOR_WEIGHT = 5


def role_of(category: str) -> Optional[str]:
    cat = (category or '').lower()
    if 'wicket' in cat:
        return 'wicket_keeper'
    if 'all' in cat and 'rounder' in cat:
        return 'allrounder'
    if 'batter' in cat or 'batsman' in cat:
        return 'batsman'
    if 'bowler' in cat:
        return 'bowler'
    return None


def features(category: str, type_: str, base_price: int) -> List[float]:
    role = role_of(category)
    t = (type_ or '').lower()
    return [
        1.0,
        1.0 if 'overseas' in t else 0.0,
        1.0 if 'uncapped' in t else 0.0,
        1.0 if role == 'batsman' else 0.0,
        1.0 if role == 'allrounder' else 0.0,
        1.0 if role == 'wicket_keeper' else 0.0,
        math.log(max(base_price, 1) / CRORE),
    ]


def _solve(a: List[List[float]], b: List[float]) -> List[float]:
    """Gaussian elimination with partial pivoting."""
    n = len(a)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[piv] = m[piv], m[i]
        for r in range(i + 1, n):
            f = m[r][i] / m[i][i]
            for c in range(i, n + 1):
                m[r][c] -= f * m[i][c]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - sum(m[i][j] * x[j] for j in range(i + 1, n))) / m[i][i]
    return x


def _usable(rows: List[Dict]) -> List[Dict]:
    return [r for r in rows if (r.get('base_price') or 0) > 0 and (r.get('amount') or 0) > 0]


def fit(rows: List[Dict]) -> Dict:
    """rows: dicts with category, type, base_price, amount (rupees). Returns weights and noise level."""
    rows = _usable(rows)
    k = len(PRIOR)
    xs = [features(r['category'], r['type'], int(r['base_price'])) for r in rows]
    ys = [math.log(int(r['amount']) / int(r['base_price'])) for r in rows]
    a = [[sum(x[i] * x[j] for x in xs) + (PULL[i] if i == j else 0.0) for j in range(k)] for i in range(k)]
    b = [sum(x[i] * y for x, y in zip(xs, ys)) + PULL[i] * PRIOR[i] for i in range(k)]
    w = _solve(a, b)
    rss = sum((y - sum(wi * xi for wi, xi in zip(w, x))) ** 2 for x, y in zip(xs, ys))
    dof = max(len(rows) - k, 0)
    sd = math.sqrt((rss + NOISE_PRIOR_WEIGHT * NOISE_PRIOR_SD ** 2) / (dof + NOISE_PRIOR_WEIGHT))
    return {'w': w, 'sd': sd, 'n': len(rows)}


def predict(model: Dict, category: str, type_: str, base_price: int) -> Dict:
    x = features(category, type_, base_price)
    mu = sum(wi * xi for wi, xi in zip(model['w'], x))
    sd = model['sd']
    return {
        'mu': mu, 'sd': sd,
        'median': base_price * math.exp(mu),
        'low': base_price * math.exp(mu - Z80 * sd),
        'high': base_price * math.exp(mu + Z80 * sd),
    }


def drivers(model: Dict, category: str, type_: str, base_price: int) -> List[Dict]:
    """The multiplicative steps from a typical premium to this player's premium."""
    x = features(category, type_, base_price)
    w = model['w']
    labels = ['Overseas', 'Uncapped', 'Batsman', 'All-rounder', 'Wicketkeeper']
    out = [{'label': 'Typical premium', 'factor': math.exp(w[0])}]
    for i, label in enumerate(labels, start=1):
        if x[i]:
            out.append({'label': label, 'factor': math.exp(w[i])})
    out.append({'label': 'Base price', 'factor': math.exp(w[6] * x[6])})
    return out


def confidence(n: int) -> str:
    return 'low' if n < 20 else 'medium' if n < 50 else 'high'


def typical_miss(rows: List[Dict]) -> Optional[float]:
    """Median error when each of the latest sales is predicted from only the sales before it."""
    rows = _usable(rows)
    k = min(12, len(rows) - 8)
    if k < 3:
        return None
    errs = []
    for i in range(len(rows) - k, len(rows)):
        m = fit(rows[:i])
        p = predict(m, rows[i]['category'], rows[i]['type'], int(rows[i]['base_price']))
        errs.append(abs(p['median'] / int(rows[i]['amount']) - 1))
    errs.sort()
    return errs[len(errs) // 2]


def normal_cdf(z: float) -> float:
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))
