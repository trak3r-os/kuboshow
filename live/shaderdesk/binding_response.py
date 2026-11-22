"""
binding_response.py

A small pure-Python module for optional signal transfer in KuboShow VJ routes.
It provides response shaping (threshold, attack/release, curve) and a stateful
bank for managing these responses per key.
"""

import math
from typing import Any, Dict, Hashable, Optional, Tuple, Union

# --- Types & Constants ---

ResponseKey = Tuple[Hashable, Hashable]
CurveName = str
VALID_CURVES = {"linear", "smoothstep", "square"}


class BindingError(ValueError):
    """Raised when binding configuration or state is invalid."""
    pass


# --- Normalization Logic ---

def _is_finite_number(x: Any) -> bool:
    if isinstance(x, bool):
        return False
    if isinstance(x, (int, float)):
        return math.isfinite(x)
    return False


def normalize_response(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Validates and normalizes a raw response configuration dictionary.

    Args:
        raw: Optional dict with keys 'threshold', 'attack', 'release', 'curve'.

    Returns:
        A normalized dict containing only non-default, valid keys.
        Empty dict if all values are default or raw is None.

    Raises:
        BindingError: If raw is not a dict, contains unknown keys, or invalid values.
    """
    if raw is None:
        return {}

    if not isinstance(raw, dict):
        raise BindingError("raw must be a dict")

    allowed_keys = {"threshold", "attack", "release", "curve"}
    unknown_keys = set(raw.keys()) - allowed_keys
    if unknown_keys:
        raise BindingError(f"Unknown keys: {unknown_keys}")

    normalized = {}

    # Threshold
    if "threshold" in raw:
        t = raw["threshold"]
        if not _is_finite_number(t):
            raise BindingError("threshold must be a finite number")
        t = float(t)
        if not (0.0 <= t <= 1.0):
            raise BindingError("threshold must be in [0, 1]")
        if t != 0.0:  # Default is 0.0
            normalized["threshold"] = t

    # Attack
    if "attack" in raw:
        a = raw["attack"]
        if not _is_finite_number(a):
            raise BindingError("attack must be a finite number")
        a = float(a)
        if not (0.0 <= a <= 5000.0):
            raise BindingError("attack must be in [0, 5000] ms")
        if a != 0.0:  # Default is 0.0
            normalized["attack"] = a

    # Release
    if "release" in raw:
        r = raw["release"]
        if not _is_finite_number(r):
            raise BindingError("release must be a finite number")
        r = float(r)
        if not (0.0 <= r <= 5000.0):
            raise BindingError("release must be in [0, 5000] ms")
        if r != 0.0:  # Default is 0.0
            normalized["release"] = r

    # Curve
    if "curve" in raw:
        c = raw["curve"]
        if not isinstance(c, str) or c not in VALID_CURVES:
            raise BindingError(f"curve must be one of {VALID_CURVES}")
        if c != "linear":  # Default is 'linear'
            normalized["curve"] = c

    return normalized


def _apply_curve(value: float, curve: str) -> float:
    """Applies the specified curve to a value in [0, 1]."""
    if curve == "linear":
        return value
    elif curve == "smoothstep":
        # Standard smoothstep: 3x^2 - 2x^3
        return value * value * (3.0 - 2.0 * value)
    elif curve == "square":
        # Square wave step: 0 if < 0.5, 1 if >= 0.5
        return 1.0 if value >= 0.5 else 0.0
    else:
        raise BindingError(f"Unknown curve: {curve}")


def _apply_threshold(value: float, threshold: float) -> float:
    """
    Applies threshold logic.
    Below threshold -> 0.
    Above threshold -> rescaled to [0, 1].
    Exactly 1.0 is a special step (returns 1.0).
    """
    if value <= threshold:
        return 0.0

    if value >= 1.0:
        return 1.0

    # Rescale: map (threshold, 1) to (0, 1)
    # New range size is (1 - threshold)
    # Offset is threshold
    rescaled = (value - threshold) / (1.0 - threshold)

    # Clamp to [0, 1] to handle floating point precision
    if rescaled < 0.0:
        return 0.0
    if rescaled > 1.0:
        return 1.0

    return rescaled


def shape_value(raw_value: float, config: Dict[str, Any]) -> float:
    """
    Applies threshold and curve to a raw value in [0, 1].

    Args:
        raw_value: Input value, expected in [0, 1].
        config: Normalized response config.

    Returns:
        Shaped value in [0, 1].
    """
    # Clamp input to [0, 1] for safety
    v = max(0.0, min(1.0, raw_value))

    threshold = config.get("threshold", 0.0)
    curve = config.get("curve", "linear")

    # Apply threshold first
    v = _apply_threshold(v, threshold)

    # Apply curve
    v = _apply_curve(v, curve)

    return v


# --- Response Bank ---

class _ResponseState:
    """Internal state for a single response key."""
    __slots__ = ('timestamp', 'filtered_value', 'last_target')

    def __init__(self, timestamp: float, filtered_value: float, last_target: float):
        self.timestamp = timestamp
        self.filtered_value = filtered_value
        self.last_target = last_target


class ResponseBank:
    """
    Manages stateful response shaping for multiple keys.

    Keys are hashable tuples (source, param).
    """

    def __init__(self):
        self._states: Dict[ResponseKey, _ResponseState] = {}

    def update(self, key: ResponseKey, response: Optional[Dict[str, Any]], value: float, now: float) -> float:
        """
        Updates the state for a key and returns the shaped output.

        Args:
            key: Hashable tuple (source, param).
            response: Raw response config dict (will be normalized).
            value: Input value in [0, 1].
            now: Current timestamp in milliseconds (monotonic preferred).

        Returns:
            Shaped output value in [0, 1].
        """
        config = normalize_response(response)

        # Clamp input value
        v_in = max(0.0, min(1.0, float(value)))

        # Calculate target based on current input and config
        target = shape_value(v_in, config)

        attack = config.get("attack", 0.0)
        release = config.get("release", 0.0)

        if key not in self._states:
            # First event: no startup deadband, return shaped value immediately
            state = _ResponseState(now, target, target)
            self._states[key] = state
            return target

        state = self._states[key]

        # Handle time rewind or same time
        if now < state.timestamp:
            elapsed_ms = 0.0
        else:
            elapsed_ms = now - state.timestamp

        # If no smoothing is configured, the value jumps immediately to the new target
        if attack == 0.0 and release == 0.0:
            state.last_target = target
            state.filtered_value = target
            state.timestamp = now
            return target

        # Advance previous filtered value toward previous target for time elapsed
        current_filtered = state.filtered_value
        prev_target = state.last_target

        if current_filtered != prev_target:
            # Determine direction
            if prev_target > current_filtered:
                # Attacking (going up)
                time_const = attack
            else:
                # Releasing (going down)
                time_const = release

            # If time_const is 0, apply target immediately (this case is handled above if both are 0,
            # but if only one is 0, we still need to handle the direction)
            if time_const == 0.0:
                current_filtered = prev_target
            else:
                # Exponential smoothing:
                tau_s = time_const / 1000.0
                elapsed_s = elapsed_ms / 1000.0

                if tau_s > 0:
                    decay = math.exp(-elapsed_s / tau_s)
                    current_filtered = prev_target + (current_filtered - prev_target) * decay
                else:
                    current_filtered = prev_target

                # Clamp to prevent floating point overshoots
                if prev_target > state.filtered_value:
                    current_filtered = min(current_filtered, prev_target)
                else:
                    current_filtered = max(current_filtered, prev_target)

        # Set new input target
        state.last_target = target
        state.filtered_value = current_filtered
        state.timestamp = now

        return current_filtered

    def sample(self, key: ResponseKey, response: Optional[Dict[str, Any]], now: float) -> Optional[float]:
        """
        Samples the current value for a key without updating the target.

        Args:
            key: Hashable tuple (source, param).
            response: Raw response config dict.
            now: Current timestamp in milliseconds.

        Returns:
            Current shaped value in [0, 1] or None if no previous state.
        """
        if key not in self._states:
            return None

        config = normalize_response(response)
        state = self._states[key]

        if now < state.timestamp:
            elapsed_ms = 0.0
        else:
            elapsed_ms = now - state.timestamp

        current_filtered = state.filtered_value
        prev_target = state.last_target

        if current_filtered != prev_target:
            if prev_target > current_filtered:
                time_const = config.get("attack", 0.0)
            else:
                time_const = config.get("release", 0.0)

            if time_const == 0.0:
                current_filtered = prev_target
            else:
                tau_s = time_const / 1000.0
                elapsed_s = elapsed_ms / 1000.0

                if tau_s > 0:
                    decay = math.exp(-elapsed_s / tau_s)
                    current_filtered = prev_target + (current_filtered - prev_target) * decay
                else:
                    current_filtered = prev_target

                if prev_target > state.filtered_value:
                    current_filtered = min(current_filtered, prev_target)
                else:
                    current_filtered = max(current_filtered, prev_target)

        return current_filtered

    def clear(self) -> None:
        """Clears all states."""
        self._states.clear()
