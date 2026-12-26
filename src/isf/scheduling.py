"""Hypothetical scheduling loss and its illustrative allocation.

loss(s, y) = c_short * max(s - y, 0) + c_excess * max(y - s, 0)
s = schedule, y = realised. Shortfall: delivered less than scheduled. The expected-loss
minimiser is the conditional quantile tau = c_excess / (c_short + c_excess).
Units are weighted MW deviations, not rupees or energy.
"""
import numpy as np


def optimal_quantile(c_short, c_excess):
    if c_short <= 0 or c_excess <= 0:
        raise ValueError("costs must be positive")
    return c_excess / (c_short + c_excess)


def loss_components(schedule, actual, c_short, c_excess):
    """(shortfall loss, excess loss), elementwise."""
    d = np.asarray(schedule, float) - np.asarray(actual, float)
    return c_short * np.maximum(d, 0), c_excess * np.maximum(-d, 0)


def allocate(short_loss, excess_loss, alpha_short, alpha_excess):
    """Split loss with hypothetical developer shares; returns developer, buyer_grid, total."""
    for a in (alpha_short, alpha_excess):
        if not 0 <= a <= 1:
            raise ValueError("shares must lie in [0, 1]")
    s, e = np.asarray(short_loss, float), np.asarray(excess_loss, float)
    dev = alpha_short * s + alpha_excess * e
    grid = (1 - alpha_short) * s + (1 - alpha_excess) * e
    if not np.allclose(dev + grid, s + e):
        raise AssertionError("allocation does not conserve total loss")
    return {"developer": dev, "buyer_grid": grid, "total": s + e}
