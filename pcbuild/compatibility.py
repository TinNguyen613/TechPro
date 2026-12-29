"""Compatibility rules for a PC build. Pure functions on specs, no database."""

from dataclasses import dataclass

OK = "ok"
ERROR = "error"
WAITING = "waiting"  # the parts this rule needs are not chosen yet


@dataclass(frozen=True)
class Check:
    label: str
    status: str
    message: str


def check_build(specs):
    """Run every rule on `specs`, a dict of slot name to that part's specs."""
    return [
        _check("CPU và mainboard", specs, ["cpu", "mainboard"], _socket),
        _check("RAM và mainboard", specs, ["ram", "mainboard"], _ram_type),
        _check("Công suất nguồn", specs, ["cpu", "gpu", "psu"], _power),
        _check("Mainboard và case", specs, ["mainboard", "case"], _form_factor),
        _check("Card đồ họa và case", specs, ["gpu", "case"], _gpu_length),
    ]


def required_watts(cpu_tdp, gpu_tdp):
    """(CPU TDP + GPU TDP) x 1.3 + 100 W, rounded up; integers avoid float error."""
    return -(-(cpu_tdp + gpu_tdp) * 13 // 10) + 100


class _MissingSpec(Exception):
    pass


def _check(label, specs, slots, rule):
    if any(slot not in specs for slot in slots):
        return Check(label, WAITING, "Chọn đủ linh kiện để kiểm tra.")
    try:
        compatible, message = rule(*(specs[slot] for slot in slots))
    except _MissingSpec:
        # Never call a build compatible when it could not be verified.
        return Check(label, ERROR, "Linh kiện thiếu thông số nên chưa kiểm tra được.")
    return Check(label, OK if compatible else ERROR, message)


def _get(specs, key, kind):
    value = specs.get(key)
    if not isinstance(value, kind) or isinstance(value, bool) or not value:
        raise _MissingSpec(key)
    return value


def _socket(cpu, mainboard):
    needed, offered = _get(cpu, "socket", str), _get(mainboard, "socket", str)
    if needed == offered:
        return True, f"Cùng socket {needed}."
    return False, f"CPU dùng socket {needed} nhưng mainboard là {offered}."


def _ram_type(ram, mainboard):
    chosen, supported = _get(ram, "ram_type", str), _get(mainboard, "ram_type", str)
    if chosen == supported:
        return True, f"Cùng chuẩn {chosen}."
    return False, f"RAM là {chosen} nhưng mainboard chỉ hỗ trợ {supported}."


def _power(cpu, gpu, psu):
    needed = required_watts(_get(cpu, "tdp_w", int), _get(gpu, "tdp_w", int))
    supplied = _get(psu, "wattage_w", int)
    if supplied >= needed:
        return True, f"Nguồn {supplied} W, cần tối thiểu {needed} W."
    return False, f"Nguồn {supplied} W không đủ, cần tối thiểu {needed} W."


def _form_factor(mainboard, case):
    size = _get(mainboard, "form_factor", str)
    supported = _get(case, "supported_form_factors", list)
    if size in supported:
        return True, f"Case lắp vừa mainboard {size}."
    names = ", ".join(str(item) for item in supported)
    return False, f"Mainboard cỡ {size} nhưng case chỉ hỗ trợ {names}."


def _gpu_length(gpu, case):
    length, limit = _get(gpu, "length_mm", int), _get(case, "max_gpu_length_mm", int)
    if length <= limit:
        return True, f"Card dài {length} mm, case cho phép tối đa {limit} mm."
    return False, f"Card dài {length} mm vượt giới hạn {limit} mm của case."
