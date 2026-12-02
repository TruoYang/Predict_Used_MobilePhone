# T6 features
import re
import pandas as pd

d = pd.read_csv("clean.csv", low_memory=False)

# not inputs
NOT_INPUTS = ["gia", "gia_ban_dau", "trang_thai", "so_gio_ton_tai", "thoi_diem_het", "lan_cuoi_thay",
              "so_lan_doi_gia", "so_lan_day_tin", "so_lan_vang", "thoi_gian_day_gan_nhat"]

f = pd.DataFrame({"list_id": d["list_id"]})

# cat cols
for c in ["hang", "dong_may", "tinh_trang", "tinh"]:
    f[c] = d[c].fillna("Không rõ")

# num cols
f["dung_luong_gb"] = d["dung_luong_gb"]
f["so_anh"] = d["so_anh"].fillna(0)
f["so_tin_da_ban_cua_nguoi_ban"] = d["so_tin_da_ban_cua_nguoi_ban"].fillna(0)

# rm price in text
GIA = (r"\d+(?:[.,]\d+)?\s*(?:tr|triệu|trieu|củ|cu|k|nghìn|ngàn|ng|đ|vnđ|vnd|m|đồng)\d*\b"
       r"|\d{1,3}(?:[.,]\d{3}){1,3}"
       r"|#\s*\d+"
       r"|giá\s*:?\s*\d+")
text = (d["tieu_de"].fillna("") + " . " + d["mo_ta"].fillna("")).str.lower()
text = text.str.replace(GIA, " ", regex=True)

# flags
CO = {
    "co_zin": r"\bzin\b|\brin\b|nguyên bản|chưa (?:qua )?sửa",
    "co_tray": r"trầy|xước|cấn|móp|tróc",
    "co_vo": r"\bvỡ|\bbể\b|\bnứt",
    "co_loi_man": r"sọc|\bám\b|\bố\b|chảy mực|lưu ảnh|thay màn|màn (?:lô|linh kiện)",
    "co_thay_pin": r"thay pin",
    "co_icloud_lock": r"icloud ẩn|icl ẩn|dính icloud|\bmdm\b|\block\b|khóa mạng",
    "co_mat_face": r"mất face|mất vân|\bmvt\b|lỗi face|ko face|không face",
    "co_xac": r"\bxác\b",
    "co_fullbox": r"full ?box|còn hộp|đủ hộp",
    "co_bao_hanh": r"còn bảo hành|bh đến|bảo hành (?:hãng )?đến",
}
for ten, p in CO.items():
    f[ten] = text.str.contains(p, regex=True).astype(int)

# pin %
pin = text.str.extract(r"pin\s*(?:còn|zin|đang|hiện tại|hiện|:|sức khỏe|sức khoẻ)?\s*(\d{2,3})\s*%?(?!\d)")[0].astype(float)
f["pin_pct"] = pin.where(pin.between(50, 100))

# check leak
lot = set(f.columns) & set(NOT_INPUTS)
assert not lot, f"Có cột không được dùng: {lot}"
assert len(f) == len(d) and f["list_id"].is_unique

f.to_csv("features.csv", index=False, encoding="utf-8-sig")
print(f"features.csv: {len(f)} dòng, {f.shape[1] - 1} input")
print(f[list(CO)].mean().mul(100).round(1).to_string())
print("pin_pct có giá trị:", round(f["pin_pct"].notna().mean() * 100, 1), "%")
