"""Sentences whose claim depends on the results, so a heading cannot outlive the numbers behind it."""


def verdict(lo, hi):
    """Reading of an interval for 'error removed': better, worse or unclear."""
    return "better" if lo > 0 else "worse" if hi < 0 else "unclear"


def span(lo, hi, unit="MW"):
    return f"{lo:+,.0f} to {hi:+,.0f} {unit}".replace("-", "−").strip()


def works(gain, other=None):
    """Heading for the effect of forecast weather on the average error; `other` is the same comparison for a second model."""
    if gain is None:
        return "The effect of forecast sunlight has not been measured"
    if other and verdict(gain["lo"], gain["hi"]) != verdict(other["lo"], other["hi"]):
        return "The effect of forecast sunlight depends on the model"
    d, pct = abs(gain["mean_diff_mw"]), abs(gain["skill"])
    return {"better": f"Forecast sunlight cuts the average error by {d:,.0f} MW, or {pct:.0%}",
            "worse": f"Forecast sunlight raises the average error by {d:,.0f} MW",
            "unclear": "Forecast sunlight has no clear effect on the average error"}[verdict(gain["lo"], gain["hi"])]


def sun_heading(raw_better, change_better, bias=0):
    """raw_better / change_better: does GFS beat persistence on the level, and on change from last week (None = unknown)."""
    if raw_better and change_better is not False:
        return "Tomorrow's sunlight can be forecast better than by repeating the last known day"
    if raw_better:
        return "The sunlight forecast gets the level right but not the day-to-day changes"
    if change_better:
        return f"The sunlight forecast reads too {'high' if bias > 0 else 'low'}, yet it anticipates brighter and duller days"
    if change_better is None:
        return "The raw sunlight forecast is no closer to the satellite than repeating the last known day"
    return "The sunlight forecast does not beat repeating the last known day"


def link_heading(lo, hi):
    if lo > 0:
        return "Days sunnier than the last week bring more power than the last week"
    return "Sunnier days bring less power, against expectation" if hi < 0 else "The link between sunlight and power is not clear"


def strength(r):
    r = abs(r)
    return "weak" if r < 0.3 else "moderate" if r < 0.7 else "strong"


def joined(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def plural(n, one, many=None):
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def hours(hs):
    """Hours as text, with runs of three or more shown as a range."""
    runs = []
    for h in sorted(hs):
        if runs and h == runs[-1][-1] + 1:
            runs[-1].append(h)
        else:
            runs.append([h])
    out = [f"{r[0]:02d}:00–{r[-1]:02d}:00" if len(r) > 2 else ", ".join(f"{h:02d}:00" for h in r) for r in runs]
    return ", ".join(out)


def against(gain, subject, other):
    """'<subject> is 12% better than <other> (95% interval 5% to 20%).' with the wording set by the interval."""
    v, rng = verdict(gain["lo"], gain["hi"]), f"95% interval {span(gain['lo'], gain['hi'])}"
    if v == "unclear":
        return f"{subject} cannot be told apart from {other}: the difference is {abs(gain['mean_diff_mw']):,.0f} MW in {'its' if gain['mean_diff_mw'] >= 0 else 'the rule’s'} favour, but the interval includes zero ({rng})."
    return f"{subject} is {abs(gain['skill']):.0%} {v} than {other}: {abs(gain['mean_diff_mw']):,.0f} MW {'less' if v == 'better' else 'more'} error ({rng})."


def fades(q):
    """True if the fixed model's lead is smaller in the later than in the earlier complete quarters; None if that cannot be judged."""
    full = q[~q.partial] if q is not None else None
    if full is None or len(full) < 2:
        return None
    k = len(full) // 2
    return bool(full.winner.iloc[k:].mean() < full.winner.iloc[:k].mean())


def lead_heading(gain, q=None):
    """Heading for the chosen model against the simple rule in the blind test."""
    if gain is None:
        return "The blind test"
    v, less = verdict(gain["lo"], gain["hi"]), fades(q)
    if v == "unclear":
        return "In the blind test the chosen model cannot be told apart from the simple rule"
    if v == "worse":
        return f"In the blind test the chosen model does {abs(gain['skill']):.0%} worse than the simple rule"
    return f"In the blind test the chosen model beats the simple rule by {gain['skill']:.0%}" + (", but the lead shrinks with time" if less else "")


def lead_over_time(q, refit=None):
    """One or two sentences on the lead by quarter; `refit` is the gain of the monthly-refitted model over the simple rule, as a share."""
    if q is None or q.empty:
        return ""

    def names(d):
        return joined(f"{r.label}{f' ({r.n_days:.0f} days only)' if r.partial else ''}" for r in d.itertuples())

    behind, less = q[q.winner < 0], fades(q)
    first = {True: "The lead shrinks over time", False: "The lead does not shrink over time", None: "The lead varies by quarter"}[less]
    first += f": the model trails the simple rule in {names(behind)}." if len(behind) else ", and it stays ahead of the simple rule in every quarter."
    lost = q[q.winner_monthly < 0]
    second = (" Refitting it every month, a secondary check, " + ("keeps it ahead in every quarter" if lost.empty else f"still leaves it behind in {names(lost)}")
              + (f" and gives a lead of {refit:.0%} overall." if refit is not None else "."))
    return first + second
