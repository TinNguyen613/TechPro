"""Ready-made builds for the demo, using SKUs created by seed_demo."""

SAMPLE_BUILDS = [
    (
        "Cấu hình mẫu tương thích",
        {
            "cpu": "CPU-I5-12400F-BOX",
            "mainboard": "MB-ASUS-B760M-A-D4",
            "ram": "RAM-KF-D4-16",
            "ssd": "SSD-NV2-1TB",
            "gpu": "GPU-ASUS-4060-BK",
            "psu": "PSU-CV550",
            "case": "CASE-H5FLOW-BK",
        },
    ),
    (
        # Breaks all five rules.
        "Cấu hình mẫu bị lỗi",
        {
            "cpu": "CPU-R5-7600-BOX",
            "mainboard": "MB-ASUS-B760M-A-D4",
            "ram": "RAM-CV-D5-32",
            "ssd": "SSD-990PRO-1TB",
            "gpu": "GPU-GIGA-4090",
            "psu": "PSU-CV650",
            "case": "CASE-NR200P-BK",
        },
    ),
]
