# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Fixed-step integrators for y' = f(t, y) with numpy state vectors.

All are deterministic (no adaptivity) so replays are bit-identical for the same inputs.
``solve_reference`` wraps SciPy's adaptive solvers for convergence studies only.
"""
from __future__ import annotations

from typing import Callable

import numpy as np

Deriv = Callable[[float, np.ndarray], np.ndarray]


def euler(f: Deriv, t: float, y: np.ndarray, dt: float) -> np.ndarray:
    return y + dt * f(t, y)


def heun(f: Deriv, t: float, y: np.ndarray, dt: float) -> np.ndarray:
    k1 = f(t, y)
    k2 = f(t + dt, y + dt * k1)
    return y + 0.5 * dt * (k1 + k2)


def rk4(f: Deriv, t: float, y: np.ndarray, dt: float) -> np.ndarray:
    k1 = f(t, y)
    k2 = f(t + 0.5 * dt, y + 0.5 * dt * k1)
    k3 = f(t + 0.5 * dt, y + 0.5 * dt * k2)
    k4 = f(t + dt, y + dt * k3)
    return y + dt / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)


def semi_implicit_euler(f: Deriv, t: float, y: np.ndarray, dt: float, n_pos: int) -> np.ndarray:
    """Symplectic (Euler-Cromer) step for states laid out as [positions(n_pos), velocities(n_pos), extras...].

    Velocities are updated first from accelerations at (x_n, v_n); positions then use v_{n+1}.
    Extra states (energy accumulators) take the explicit-Euler increment.
    """
    d = f(t, y)
    out = y + dt * d
    out[:n_pos] = y[:n_pos] + dt * out[n_pos:2 * n_pos]
    return out


INTEGRATORS = {"euler": euler, "heun": heun, "rk4": rk4, "semi_implicit_euler": semi_implicit_euler}


def solve_reference(f: Deriv, t0: float, y0: np.ndarray, t1: float, method: str = "DOP853",
                    rtol: float = 1e-10, atol: float = 1e-10) -> np.ndarray:
    from scipy.integrate import solve_ivp
    sol = solve_ivp(f, (t0, t1), y0, method=method, rtol=rtol, atol=atol)
    if not sol.success:
        raise RuntimeError(sol.message)
    return sol.y[:, -1]
