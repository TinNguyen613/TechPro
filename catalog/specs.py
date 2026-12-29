"""Vietnamese labels and units for the keys used in ProductVariant.specs."""

# key: (label, unit); rows are displayed in this order.
SPEC_LABELS = {
    "socket": ("Socket", ""),
    "chipset": ("Chipset", ""),
    "cores": ("Số nhân", ""),
    "threads": ("Số luồng", ""),
    "boost_ghz": ("Xung nhịp tối đa", "GHz"),
    "integrated_graphics": ("Đồ họa tích hợp", ""),
    "ram_type": ("Loại RAM", ""),
    "ram_slots": ("Số khe RAM", ""),
    "capacity_gb": ("Dung lượng", "GB"),
    "modules": ("Số thanh", ""),
    "bus_mhz": ("Tốc độ bus", "MHz"),
    "interface": ("Giao tiếp", ""),
    "read_mbps": ("Tốc độ đọc", "MB/s"),
    "write_mbps": ("Tốc độ ghi", "MB/s"),
    "vram_gb": ("Bộ nhớ đồ họa", "GB"),
    "memory_type": ("Loại bộ nhớ", ""),
    "length_mm": ("Chiều dài card", "mm"),
    "tdp_w": ("Công suất tiêu thụ (TDP)", "W"),
    "wattage_w": ("Công suất nguồn", "W"),
    "efficiency": ("Chuẩn hiệu suất", ""),
    "modular": ("Dây rời (modular)", ""),
    "form_factor": ("Kích cỡ", ""),
    "supported_form_factors": ("Mainboard hỗ trợ", ""),
    "max_gpu_length_mm": ("Chiều dài card tối đa", "mm"),
    "size_inch": ("Kích thước màn hình", "inch"),
    "resolution": ("Độ phân giải", ""),
    "panel": ("Tấm nền", ""),
    "refresh_hz": ("Tần số quét", "Hz"),
    "switch": ("Switch", ""),
    "layout": ("Kiểu bố trí phím", ""),
    "backlight": ("Đèn nền", ""),
    "max_dpi": ("Độ nhạy tối đa", "DPI"),
    "buttons": ("Số nút", ""),
    "technology": ("Công nghệ in", ""),
    "paper_size": ("Khổ giấy", ""),
    "speed_ppm": ("Tốc độ in", "trang/phút"),
    "auto_duplex": ("In hai mặt tự động", ""),
    "cartridge": ("Loại mực", ""),
    "ink_type": ("Loại mực", ""),
    "yield_pages": ("Số trang in", "trang"),
    "volume_ml": ("Dung tích", "ml"),
    "compatible_with": ("Dùng cho", ""),
    "connection": ("Kết nối", ""),
    "color": ("Màu sắc", ""),
}


def spec_rows(variants):
    """One row per spec, with a cell for each variant; unknown keys go last."""
    used = {key: None for variant in variants for key in variant.specs}
    keys = [key for key in SPEC_LABELS if key in used]
    keys += [key for key in used if key not in SPEC_LABELS]
    rows = []
    for key in keys:
        label, unit = SPEC_LABELS.get(key, (key, ""))
        cells = [
            {"variant": variant, "value": _text(variant.specs.get(key)), "unit": unit}
            for variant in variants
        ]
        rows.append({"label": label, "cells": cells})
    return rows


def _text(value):
    return ", ".join(str(item) for item in value) if isinstance(value, list) else value
