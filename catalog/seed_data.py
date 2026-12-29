"""Demo catalogue. Prices are illustrative VND amounts, not live market prices.

Each product carries specs shared by its variants; a variant tuple is
(name, sku, list_price, sale_price, on_hand, extra_specs).
"""

# (slug, name, parent slug)
CATEGORIES = [
    ("linh-kien", "Linh kiện máy tính", None),
    ("phu-kien", "Phụ kiện máy tính", None),
    ("thiet-bi-in", "Thiết bị in ấn", None),
    ("cpu", "CPU", "linh-kien"),
    ("mainboard", "Mainboard", "linh-kien"),
    ("ram", "RAM", "linh-kien"),
    ("ssd", "SSD", "linh-kien"),
    ("gpu", "Card đồ họa", "linh-kien"),
    ("psu", "Nguồn máy tính", "linh-kien"),
    ("case", "Vỏ case", "linh-kien"),
    ("chuot", "Chuột", "phu-kien"),
    ("ban-phim", "Bàn phím", "phu-kien"),
    ("man-hinh", "Màn hình", "phu-kien"),
    ("may-in", "Máy in", "thiet-bi-in"),
    ("muc-in", "Mực in", "thiet-bi-in"),
]

BRANDS = {
    "intel": "Intel",
    "amd": "AMD",
    "asus": "ASUS",
    "msi": "MSI",
    "gigabyte": "Gigabyte",
    "kingston": "Kingston",
    "corsair": "Corsair",
    "samsung": "Samsung",
    "nzxt": "NZXT",
    "cooler-master": "Cooler Master",
    "logitech": "Logitech",
    "keychron": "Keychron",
    "dell": "Dell",
    "lg": "LG",
    "canon": "Canon",
    "hp": "HP",
    "brother": "Brother",
    "epson": "Epson",
}


def _product(category, brand, slug, name, description, specs, variants):
    return {
        "category": category,
        "brand": brand,
        "slug": slug,
        "name": name,
        "description": description,
        "variants": [
            {
                "name": variant_name,
                "sku": sku,
                "list_price": list_price,
                "sale_price": sale_price,
                "on_hand": on_hand,
                "specs": {**specs, **extra},
            }
            for variant_name, sku, list_price, sale_price, on_hand, extra in variants
        ],
    }


PRODUCTS = [
    # --- CPU -----------------------------------------------------------------
    _product(
        "cpu", "intel", "intel-core-i5-12400f", "CPU Intel Core i5-12400F",
        "6 nhân 12 luồng, lựa chọn phổ biến cho máy chơi game tầm trung. Cần card đồ họa rời.",
        {"socket": "LGA1700", "cores": 6, "threads": 12, "boost_ghz": 4.4, "tdp_w": 65,
         "integrated_graphics": "Không"},
        [("Tray", "CPU-I5-12400F-TRAY", 3290000, 2690000, 20, {}),
         ("Box", "CPU-I5-12400F-BOX", 3690000, 3090000, 15, {})],
    ),
    _product(
        "cpu", "intel", "intel-core-i5-14600k", "CPU Intel Core i5-14600K",
        "14 nhân 20 luồng, mở khóa ép xung, mạnh cả chơi game lẫn dựng phim.",
        {"socket": "LGA1700", "cores": 14, "threads": 20, "boost_ghz": 5.3, "tdp_w": 125,
         "integrated_graphics": "Intel UHD 770"},
        [("Box", "CPU-I5-14600K-BOX", 7490000, 6490000, 10, {})],
    ),
    _product(
        "cpu", "amd", "amd-ryzen-5-5600", "CPU AMD Ryzen 5 5600",
        "6 nhân 12 luồng trên nền tảng AM4, chi phí hợp lý. Cần card đồ họa rời.",
        {"socket": "AM4", "cores": 6, "threads": 12, "boost_ghz": 4.4, "tdp_w": 65,
         "integrated_graphics": "Không"},
        [("Tray", "CPU-R5-5600-TRAY", 2990000, 2290000, 18, {}),
         ("Box", "CPU-R5-5600-BOX", 3290000, 2690000, 12, {})],
    ),
    _product(
        "cpu", "amd", "amd-ryzen-5-7600", "CPU AMD Ryzen 5 7600",
        "6 nhân 12 luồng, nền tảng AM5 dùng RAM DDR5, có sẵn đồ họa tích hợp.",
        {"socket": "AM5", "cores": 6, "threads": 12, "boost_ghz": 5.1, "tdp_w": 65,
         "integrated_graphics": "AMD Radeon Graphics"},
        [("Box", "CPU-R5-7600-BOX", 5790000, 4990000, 14, {})],
    ),
    _product(
        "cpu", "amd", "amd-ryzen-7-7800x3d", "CPU AMD Ryzen 7 7800X3D",
        "8 nhân 16 luồng với 3D V-Cache, tối ưu cho chơi game.",
        {"socket": "AM5", "cores": 8, "threads": 16, "boost_ghz": 5.0, "tdp_w": 120,
         "integrated_graphics": "AMD Radeon Graphics"},
        [("Box", "CPU-R7-7800X3D-BOX", 11990000, 10490000, 1, {})],
    ),
    # --- Mainboard -----------------------------------------------------------
    _product(
        "mainboard", "msi", "msi-pro-h610m-e-ddr4", "Mainboard MSI PRO H610M-E DDR4",
        "Bo mạch chủ nhỏ gọn cho CPU Intel thế hệ 12, 13, 14.",
        {"socket": "LGA1700", "chipset": "Intel H610", "ram_type": "DDR4", "ram_slots": 2,
         "form_factor": "Micro-ATX"},
        [("Tiêu chuẩn", "MB-MSI-H610M-E-D4", 2090000, 1790000, 16, {})],
    ),
    _product(
        "mainboard", "asus", "asus-prime-b760m-a", "Mainboard ASUS PRIME B760M-A",
        "Bo mạch chủ Intel B760, có hai phiên bản dùng RAM DDR4 hoặc DDR5.",
        {"socket": "LGA1700", "chipset": "Intel B760", "ram_slots": 4,
         "form_factor": "Micro-ATX"},
        [("DDR4", "MB-ASUS-B760M-A-D4", 3590000, 3190000, 12, {"ram_type": "DDR4"}),
         ("DDR5", "MB-ASUS-B760M-A-D5", 3890000, 3490000, 10, {"ram_type": "DDR5"})],
    ),
    _product(
        "mainboard", "gigabyte", "gigabyte-b550m-ds3h", "Mainboard Gigabyte B550M DS3H",
        "Bo mạch chủ AM4 bền bỉ cho dòng Ryzen 5000.",
        {"socket": "AM4", "chipset": "AMD B550", "ram_type": "DDR4", "ram_slots": 4,
         "form_factor": "Micro-ATX"},
        [("Tiêu chuẩn", "MB-GIGA-B550M-DS3H", 2690000, 2290000, 11, {})],
    ),
    _product(
        "mainboard", "msi", "msi-mag-b650-tomahawk-wifi", "Mainboard MSI MAG B650 TOMAHAWK WIFI",
        "Bo mạch chủ ATX cho Ryzen 7000, tản nhiệt VRM lớn, có sẵn Wi-Fi.",
        {"socket": "AM5", "chipset": "AMD B650", "ram_type": "DDR5", "ram_slots": 4,
         "form_factor": "ATX"},
        [("Tiêu chuẩn", "MB-MSI-B650-TOMAHAWK", 6290000, 5490000, 9, {})],
    ),
    _product(
        "mainboard", "asus", "asus-rog-strix-b650e-i-gaming-wifi",
        "Mainboard ASUS ROG STRIX B650E-I GAMING WIFI",
        "Bo mạch chủ Mini-ITX cao cấp cho cấu hình AM5 nhỏ gọn.",
        {"socket": "AM5", "chipset": "AMD B650E", "ram_type": "DDR5", "ram_slots": 2,
         "form_factor": "Mini-ITX"},
        [("Tiêu chuẩn", "MB-ASUS-B650E-I", 8490000, 7690000, 5, {})],
    ),
    # --- RAM -----------------------------------------------------------------
    _product(
        "ram", "kingston", "kingston-fury-beast-ddr4-3200", "RAM Kingston FURY Beast DDR4 3200",
        "RAM DDR4 tản nhiệt nhôm, phù hợp nền tảng LGA1700 DDR4 và AM4.",
        {"ram_type": "DDR4", "bus_mhz": 3200},
        [("8GB (1x8GB)", "RAM-KF-D4-8", 690000, 550000, 40, {"capacity_gb": 8, "modules": 1}),
         ("16GB (2x8GB)", "RAM-KF-D4-16", 1290000, 1050000, 35, {"capacity_gb": 16, "modules": 2}),
         ("32GB (2x16GB)", "RAM-KF-D4-32", 2390000, 1990000, 20,
          {"capacity_gb": 32, "modules": 2})],
    ),
    _product(
        "ram", "corsair", "corsair-vengeance-ddr5-6000", "RAM Corsair Vengeance DDR5 6000",
        "RAM DDR5 bus cao cho nền tảng AM5 và LGA1700 DDR5.",
        {"ram_type": "DDR5", "bus_mhz": 6000},
        [("32GB (2x16GB)", "RAM-CV-D5-32", 3490000, 2990000, 22, {"capacity_gb": 32, "modules": 2}),
         ("64GB (2x32GB)", "RAM-CV-D5-64", 6490000, 5690000, 8,
          {"capacity_gb": 64, "modules": 2})],
    ),
    # --- SSD -----------------------------------------------------------------
    _product(
        "ssd", "kingston", "kingston-nv2", "SSD Kingston NV2 NVMe",
        "Ổ cứng NVMe giá tốt cho máy văn phòng và học tập.",
        {"interface": "PCIe 4.0 x4 NVMe", "form_factor": "M.2 2280"},
        [("500GB", "SSD-NV2-500", 1190000, 950000, 30,
          {"capacity_gb": 500, "read_mbps": 3500, "write_mbps": 2100}),
         ("1TB", "SSD-NV2-1TB", 1890000, 1550000, 28,
          {"capacity_gb": 1000, "read_mbps": 3500, "write_mbps": 2100}),
         ("2TB", "SSD-NV2-2TB", 3390000, 2890000, 12,
          {"capacity_gb": 2000, "read_mbps": 3500, "write_mbps": 2800})],
    ),
    _product(
        "ssd", "samsung", "samsung-990-pro", "SSD Samsung 990 PRO NVMe",
        "Ổ cứng NVMe hiệu năng cao cho game thủ và người dựng phim.",
        {"interface": "PCIe 4.0 x4 NVMe", "form_factor": "M.2 2280",
         "read_mbps": 7450, "write_mbps": 6900},
        [("1TB", "SSD-990PRO-1TB", 3490000, 2890000, 16, {"capacity_gb": 1000}),
         ("2TB", "SSD-990PRO-2TB", 5990000, 4990000, 7, {"capacity_gb": 2000})],
    ),
    # --- GPU -----------------------------------------------------------------
    _product(
        "gpu", "asus", "asus-dual-rtx-4060-oc-8gb", "Card đồ họa ASUS Dual GeForce RTX 4060 OC 8GB",
        "Card 2 quạt nhỏ gọn, chơi tốt game Full HD.",
        {"vram_gb": 8, "memory_type": "GDDR6", "tdp_w": 115, "length_mm": 227},
        [("Đen", "GPU-ASUS-4060-BK", 8990000, 7990000, 13, {}),
         ("Trắng", "GPU-ASUS-4060-WH", 9290000, 8290000, 6, {})],
    ),
    _product(
        "gpu", "msi", "msi-rtx-4070-super-ventus-2x-oc",
        "Card đồ họa MSI GeForce RTX 4070 SUPER VENTUS 2X OC 12GB",
        "Hiệu năng mạnh ở độ phân giải 2K.",
        {"vram_gb": 12, "memory_type": "GDDR6X", "tdp_w": 220, "length_mm": 242},
        [("Tiêu chuẩn", "GPU-MSI-4070S", 18990000, 16990000, 7, {})],
    ),
    _product(
        "gpu", "gigabyte", "gigabyte-rtx-4090-gaming-oc",
        "Card đồ họa Gigabyte GeForce RTX 4090 GAMING OC 24GB",
        "Card cao cấp cho 4K và AI. Kích thước lớn, cần case rộng và nguồn công suất cao.",
        {"vram_gb": 24, "memory_type": "GDDR6X", "tdp_w": 450, "length_mm": 340},
        [("Tiêu chuẩn", "GPU-GIGA-4090", 59990000, 54990000, 3, {})],
    ),
    # --- PSU -----------------------------------------------------------------
    _product(
        "psu", "corsair", "corsair-cv-series", "Nguồn Corsair CV Series 80 Plus Bronze",
        "Nguồn ổn định cho cấu hình phổ thông.",
        {"efficiency": "80 Plus Bronze", "modular": "Không"},
        [("550W", "PSU-CV550", 1390000, 1190000, 20, {"wattage_w": 550}),
         ("650W", "PSU-CV650", 1690000, 1450000, 17, {"wattage_w": 650})],
    ),
    _product(
        "psu", "corsair", "corsair-rme-series", "Nguồn Corsair RMe Series 80 Plus Gold",
        "Nguồn full modular, chạy êm, dành cho cấu hình mạnh.",
        {"efficiency": "80 Plus Gold", "modular": "Toàn phần"},
        [("750W", "PSU-RM750E", 2890000, 2490000, 14, {"wattage_w": 750}),
         ("850W", "PSU-RM850E", 3390000, 2990000, 11, {"wattage_w": 850}),
         ("1000W", "PSU-RM1000E", 4490000, 3990000, 6, {"wattage_w": 1000})],
    ),
    # --- Case ----------------------------------------------------------------
    _product(
        "case", "nzxt", "nzxt-h5-flow", "Vỏ case NZXT H5 Flow",
        "Case ATX thoáng khí, mặt trước lưới.",
        {"supported_form_factors": ["ATX", "Micro-ATX", "Mini-ITX"], "max_gpu_length_mm": 365},
        [("Đen", "CASE-H5FLOW-BK", 2490000, 2190000, 10, {}),
         ("Trắng", "CASE-H5FLOW-WH", 2590000, 2290000, 8, {})],
    ),
    _product(
        "case", "cooler-master", "cooler-master-masterbox-q300l",
        "Vỏ case Cooler Master MasterBox Q300L",
        "Case Micro-ATX nhỏ gọn, có lưới lọc bụi nam châm.",
        {"supported_form_factors": ["Micro-ATX", "Mini-ITX"], "max_gpu_length_mm": 360},
        [("Đen", "CASE-Q300L-BK", 1290000, 990000, 15, {})],
    ),
    _product(
        "case", "cooler-master", "cooler-master-masterbox-nr200p",
        "Vỏ case Cooler Master MasterBox NR200P",
        "Case Mini-ITX cho cấu hình nhỏ gọn.",
        {"supported_form_factors": ["Mini-ITX"], "max_gpu_length_mm": 330},
        [("Đen", "CASE-NR200P-BK", 2690000, 2390000, 6, {}),
         ("Trắng", "CASE-NR200P-WH", 2790000, 2490000, 4, {})],
    ),
    # --- Mouse ---------------------------------------------------------------
    _product(
        "chuot", "logitech", "logitech-g102-lightsync", "Chuột gaming Logitech G102 LIGHTSYNC",
        "Chuột chơi game có dây, 6 nút lập trình được, đèn RGB.",
        {"connection": "Có dây USB", "max_dpi": 8000, "buttons": 6},
        [("Đen", "MOUSE-G102-BK", 599000, 399000, 50, {"color": "Đen"}),
         ("Trắng", "MOUSE-G102-WH", 599000, 409000, 35, {"color": "Trắng"})],
    ),
    _product(
        "chuot", "logitech", "logitech-m170", "Chuột không dây Logitech M170",
        "Chuột không dây gọn nhẹ cho văn phòng.",
        {"connection": "Không dây 2.4GHz", "max_dpi": 1000, "buttons": 3},
        [("Đen", "MOUSE-M170-BK", 249000, 199000, 60, {"color": "Đen"}),
         ("Xanh", "MOUSE-M170-BL", 249000, 199000, 0, {"color": "Xanh"})],
    ),
    # --- Keyboard ------------------------------------------------------------
    _product(
        "ban-phim", "logitech", "logitech-g413", "Bàn phím cơ Logitech G413",
        "Bàn phím cơ khung nhôm, đèn nền, gõ chắc tay.",
        {"connection": "Có dây USB", "layout": "Full-size", "switch": "Romer-G Tactile"},
        [("Carbon", "KB-G413-CB", 2490000, 1990000, 18, {"color": "Đen", "backlight": "Đỏ"}),
         ("Silver", "KB-G413-SV", 2490000, 2090000, 9, {"color": "Bạc", "backlight": "Trắng"})],
    ),
    _product(
        "ban-phim", "keychron", "keychron-k2", "Bàn phím cơ không dây Keychron K2",
        "Bàn phím 75% kết nối Bluetooth hoặc USB-C, dùng tốt cho cả Windows và macOS.",
        {"connection": "Bluetooth / USB-C", "layout": "75%", "backlight": "Trắng"},
        [("Red switch", "KB-K2-RED", 2190000, 1890000, 14, {"switch": "Gateron Red"}),
         ("Blue switch", "KB-K2-BLUE", 2190000, 1890000, 10, {"switch": "Gateron Blue"}),
         ("Brown switch", "KB-K2-BROWN", 2190000, 1890000, 12, {"switch": "Gateron Brown"})],
    ),
    # --- Monitor -------------------------------------------------------------
    _product(
        "man-hinh", "dell", "dell-ultrasharp", "Màn hình Dell UltraSharp",
        "Màn hình IPS Black màu sắc chính xác cho văn phòng và thiết kế.",
        {"refresh_hz": 120},
        [("U2424H 23.8 inch", "MON-U2424H", 6490000, 5790000, 9,
          {"size_inch": 23.8, "resolution": "1920 x 1080", "panel": "IPS"}),
         ("U2724D 27 inch", "MON-U2724D", 11490000, 9990000, 6,
          {"size_inch": 27, "resolution": "2560 x 1440", "panel": "IPS Black"})],
    ),
    _product(
        "man-hinh", "lg", "lg-ultragear-27gp850", "Màn hình LG UltraGear 27GP850",
        "Màn hình gaming 2K tần số quét cao.",
        {"size_inch": 27, "resolution": "2560 x 1440", "panel": "Nano IPS", "refresh_hz": 165},
        [("Tiêu chuẩn", "MON-27GP850", 9990000, 8490000, 8, {})],
    ),
    # --- Printer -------------------------------------------------------------
    _product(
        "may-in", "canon", "canon-lbp6030", "Máy in laser Canon LBP6030",
        "Máy in laser đen trắng nhỏ gọn cho gia đình và văn phòng nhỏ.",
        {"technology": "Laser đen trắng", "paper_size": "A4", "speed_ppm": 18,
         "auto_duplex": "Không", "cartridge": "Canon 325"},
        [("USB", "PRN-LBP6030", 4290000, 3990000, 15, {"connection": "USB"}),
         ("Wi-Fi (6030w)", "PRN-LBP6030W", 4990000, 4590000, 8, {"connection": "USB / Wi-Fi"})],
    ),
    _product(
        "may-in", "hp", "hp-laserjet-m211dw", "Máy in laser HP LaserJet M211dw",
        "In hai mặt tự động, kết nối không dây.",
        {"technology": "Laser đen trắng", "paper_size": "A4", "speed_ppm": 29,
         "auto_duplex": "Có", "connection": "USB / LAN / Wi-Fi", "cartridge": "HP 136A"},
        [("Tiêu chuẩn", "PRN-M211DW", 4490000, 3890000, 10, {})],
    ),
    _product(
        "may-in", "brother", "brother-hl-l2321d", "Máy in laser Brother HL-L2321D",
        "Tốc độ in cao, tự động đảo mặt, tiết kiệm giấy.",
        {"technology": "Laser đen trắng", "paper_size": "A4", "speed_ppm": 30,
         "auto_duplex": "Có", "connection": "USB", "cartridge": "Brother TN-2385"},
        [("Tiêu chuẩn", "PRN-L2321D", 3990000, 3490000, 12, {})],
    ),
    _product(
        "may-in", "epson", "epson-ecotank-l3250", "Máy in phun màu Epson EcoTank L3250",
        "Máy in đa năng in, scan, copy với bình mực dung tích lớn.",
        {"technology": "Phun màu", "paper_size": "A4", "auto_duplex": "Không",
         "connection": "USB / Wi-Fi", "cartridge": "Epson 003"},
        [("Tiêu chuẩn", "PRN-L3250", 5290000, 4690000, 11, {})],
    ),
    # --- Ink and toner -------------------------------------------------------
    _product(
        "muc-in", "canon", "muc-canon-325", "Hộp mực Canon 325",
        "Hộp mực laser cho máy in Canon LBP6030.",
        {"ink_type": "Mực laser", "color": "Đen", "yield_pages": 1600,
         "compatible_with": "Canon LBP6030, LBP6030w"},
        [("Hộp đơn", "INK-CANON-325", 1690000, 1490000, 25, {})],
    ),
    _product(
        "muc-in", "hp", "muc-hp-136a", "Hộp mực HP 136A (W1360A)",
        "Hộp mực laser cho máy in HP LaserJet M211dw.",
        {"ink_type": "Mực laser", "color": "Đen", "yield_pages": 1150,
         "compatible_with": "HP LaserJet M211dw"},
        [("Hộp đơn", "INK-HP-136A", 1590000, 1390000, 20, {})],
    ),
    _product(
        "muc-in", "brother", "muc-brother-tn-2385", "Hộp mực Brother TN-2385",
        "Hộp mực laser năng suất cao cho máy in Brother HL-L2321D.",
        {"ink_type": "Mực laser", "color": "Đen", "yield_pages": 2600,
         "compatible_with": "Brother HL-L2321D"},
        [("Hộp đơn", "INK-BROTHER-TN2385", 1490000, 1290000, 18, {})],
    ),
    _product(
        "muc-in", "epson", "muc-epson-003", "Mực nước Epson 003",
        "Mực nước chính hãng cho dòng Epson EcoTank.",
        {"ink_type": "Mực nước", "volume_ml": 65, "compatible_with": "Epson EcoTank L3250"},
        [("Đen", "INK-EPSON-003-BK", 220000, 190000, 45, {"color": "Đen"}),
         ("Xanh", "INK-EPSON-003-C", 220000, 190000, 30, {"color": "Xanh (Cyan)"}),
         ("Bộ 3 màu", "INK-EPSON-003-CMY", 660000, 550000, 16,
          {"color": "Xanh, Hồng, Vàng"})],
    ),
]

SUPPLIERS = ["Canon Việt Nam", "Nhà phân phối linh kiện (demo)", "Nhà phân phối thiết bị in (demo)"]

DISCOUNT_CODES = [
    {"code": "PCZONE10", "kind": "percent", "value": 10, "max_discount": 500000,
     "min_subtotal": 500000, "is_active": True},
    {"code": "GIAM50K", "kind": "fixed", "value": 50000, "max_discount": None,
     "min_subtotal": 300000, "is_active": True},
    {"code": "BUILDPC", "kind": "percent", "value": 5, "max_discount": 1000000,
     "min_subtotal": 15000000, "is_active": True},
    {"code": "HETHAN", "kind": "percent", "value": 20, "max_discount": None,
     "min_subtotal": 0, "is_active": False},
]

# Seller printed on demo invoices; made up on purpose. The real one is entered in the admin.
BUSINESS = {
    "name": "Cửa hàng PCZONE (dữ liệu demo)",
    "tax_code": "0000000000",
    "address": "Địa chỉ demo, Tuy Hòa",
    "phone": "0900000000",
    "email": "hoadon@example.com",
    "representative": "Người đại diện demo",
}
