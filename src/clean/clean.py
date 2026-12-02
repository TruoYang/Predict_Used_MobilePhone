# T2 clean

import re
import pandas as pd

FILE_VAO = "theo_doi_20261202.csv"
FILE_SUA_TAY = "sua_tay.csv"
FILE_RA = "clean.csv"

# load
df = pd.read_csv(FILE_VAO, low_memory=False)
truoc = df.copy()
print(f"Đọc {len(df)} tin từ {FILE_VAO}")

# utc -> vn +7h
COT_THOI_GIAN = ["thoi_gian_dang", "lan_dau_thay", "lan_cuoi_thay", "thoi_diem_het", "thoi_gian_day_gan_nhat"]
for c in COT_THOI_GIAN:
    df[c] = pd.to_datetime(df[c], errors="coerce") + pd.Timedelta(hours=7)

lan_cao_dau = df["lan_dau_thay"].min()
df["het_truoc_quet_dau"] = (df["lan_dau_thay"] == lan_cao_dau) & (df["lan_cuoi_thay"] == lan_cao_dau)


# norm name, vd Z Fold5 = Z Fold 5
def khoa(ten, hang):
    s = str(ten).lower().strip()
    s = re.sub(r"^(galaxy|google|xiaomi|apple)\s+", "", s)
    if hang == "Xiaomi":
        s = re.sub(r"^mi\s+", "", s)
    return re.sub(r"\s+", "", s)


# dong khac -> NA
df["dong_may"] = df["dong_may"].astype("string").str.strip()
df["nguon_dong_may"] = pd.Series("api", index=df.index, dtype="string")
la_khac = df["dong_may"].isna() | df["dong_may"].isin(["Dòng khác", ""])
df.loc[la_khac, "dong_may"] = pd.NA

# merge same model
dem = df.dropna(subset=["dong_may"]).groupby(["hang", "dong_may"]).size().reset_index(name="n")
dem = dem[dem["n"] >= 3]
dem["k"] = [khoa(t, h) for t, h in zip(dem["dong_may"], dem["hang"])]
ten_chuan = dem.sort_values(["n", "dong_may"], ascending=[False, True]).drop_duplicates(["hang", "k"]).set_index(["hang", "k"])["dong_may"]

df["dong_may"] = [
    ten_chuan.get((h, khoa(t, h)), t) if pd.notna(t) else t
    for t, h in zip(df["dong_may"], df["hang"])
]


# search model in title
def mau_regex(ten):
    phan = [re.escape(p) for p in str(ten).lower().split()]
    return r"\s*".join(phan)


def ten_hang_regex(h):
    ten = [re.escape(str(h).lower().split()[0])]
    if h == "Xiaomi":
        ten.append("mi")
    return "(?:" + "|".join(ten) + ")"


# long name first
TU_DIEN = {}
for h, nhom in ten_chuan.groupby(level=0):
    ds = sorted(set(nhom.values), key=lambda s: (-len(str(s)), str(s)))
    TU_DIEN[h] = []
    for t in ds:
        if re.fullmatch(r"\d+(\.\d+)?", str(t)):
            rx = r"(?<![\w])" + ten_hang_regex(h) + r"\s*" + re.escape(str(t)) + r"(?![\w.])"
        else:
            rx = r"(?<![\w])" + mau_regex(t) + r"(?![\w])"
        TU_DIEN[h].append((re.compile(rx), t))


# only iphone & galaxy
def tim_iphone(van_ban):
    s = str(van_ban).lower()
    if re.search(r"iphone\s*air", s):
        return "iPhone Air"
    m = re.search(r"iphone\s*(\d{1,2}|xs\s*max|xs|xr|x|se)\s*(pro\s*max|promax|prm|pro|plus|max|mini)?(?![a-z])", s)
    if not m:
        return None
    so = m.group(1).upper().replace(" ", " ")
    so = {"XSMAX": "XS Max", "XS MAX": "XS Max"}.get(re.sub(r"\s+", " ", so), so)
    duoi = {"pro max": "Pro Max", "promax": "Pro Max", "prm": "Pro Max", "pro": "Pro",
            "plus": "Plus", "max": "Max", "mini": "mini"}.get(re.sub(r"\s+", " ", m.group(2) or ""), "")
    return f"iPhone {so} {duoi}".strip()


def tim_galaxy(van_ban):
    s = str(van_ban).lower()
    m = re.search(r"(z\s*fold|z\s*flip|note|s|a|m)\s*(\d{1,2})\s*(ultra|plus|\+|fe|edge)?(?![\w])", s)
    if not m:
        return None
    dong = {"zfold": "Z Fold", "zflip": "Z Flip", "note": "Note"}.get(re.sub(r"\s+", "", m.group(1)), m.group(1).upper())
    duoi = {"ultra": " Ultra", "plus": " Plus", "+": " Plus", "fe": " FE", "edge": " Edge"}.get(m.group(3) or "", "")
    sep = " " if dong in ("Z Fold", "Z Flip", "Note") else ""
    return f"Galaxy {dong}{sep}{m.group(2)}{duoi}"


def tim_dong_may(hang, van_ban):
    if pd.isna(van_ban):
        return None
    if hang == "Apple":
        return tim_iphone(van_ban)
    if hang == "Samsung":
        ket_qua = tim_galaxy(van_ban)
        if ket_qua:
            return ten_chuan.get((hang, khoa(ket_qua, hang)), ket_qua)
    s = str(van_ban).lower()
    for rx, ten in TU_DIEN.get(hang, []):
        if rx.search(s):
            return ten
    return None


# model chi co so, check lai voi title
chi_so = df["dong_may"].astype("string").str.fullmatch(r"\d+(\.\d+)?").fillna(False)
for i in df.index[chi_so]:
    so, tieu_de, hang = df.at[i, "dong_may"], str(df.at[i, "tieu_de"]).lower(), df.at[i, "hang"]
    tim = tim_dong_may(hang, tieu_de)
    if tim and so in str(tim) and len(str(tim)) > len(so):
        df.at[i, "dong_may"], df.at[i, "nguon_dong_may"] = tim, "tieu_de"
    elif not re.search(r"(?<![\w.])" + re.escape(so) + r"(?![\w.])", tieu_de):
        df.at[i, "dong_may"] = pd.NA
print(f"Tên dòng máy chỉ có số: {chi_so.sum()} tin, "
      f"{(chi_so & df['dong_may'].isna()).sum()} tin bị xóa vì không khớp tiêu đề")

# fill model tu title
for cot in ["tieu_de"]:
    thieu = df["dong_may"].isna()
    tim = [tim_dong_may(h, v) for h, v in zip(df.loc[thieu, "hang"], df.loc[thieu, cot])]
    df.loc[thieu, "dong_may"] = pd.array(tim, dtype="string")
    df.loc[thieu & df["dong_may"].notna(), "nguon_dong_may"] = cot
df.loc[df["dong_may"].isna(), "nguon_dong_may"] = pd.NA

# storage -> GB
DUNG_LUONG_API = {"< 8GB": 4, "8 GB": 8, "16 GB": 16, "32 GB": 32, "64 GB": 64, "128 GB": 128,
                  "256 GB": 256, "512 GB": 512, "1 TB": 1024, "2 TB": 2048, "> 2 TB": 4096}
HOP_LE = {16, 32, 64, 128, 256, 512, 1024, 2048}


def tim_dung_luong(van_ban):
    if pd.isna(van_ban):
        return None
    s = str(van_ban).lower()
    m = re.search(r"(?<!\d)(\d{1,2})\s*(?:gb)?\s*[/\-|]\s*(\d{2,4}|1|2)\s*(gb|g|tb|t)?(?![\d])", s)
    if m:
        so = int(m.group(2)) * (1024 if (m.group(3) or "").startswith("t") or m.group(2) in ("1", "2") else 1)
        if so in HOP_LE:
            return so
    ung_vien = [int(x) * 1024 for x in re.findall(r"(?<!\d)([12])\s*tb\b", s)]
    ung_vien += [int(x) for x in re.findall(r"(?<!\d)(\d{2,3})\s*g(?:b)?\b", s)]
    ung_vien = [x for x in ung_vien if x in HOP_LE]
    return max(ung_vien) if ung_vien else None


df["dung_luong_gb"] = df["dung_luong"].map(DUNG_LUONG_API).astype("Float64")
df["nguon_dung_luong"] = pd.Series(pd.NA, index=df.index, dtype="string")
df.loc[df["dung_luong_gb"].notna(), "nguon_dung_luong"] = "api"
for cot in ["tieu_de", "mo_ta"]:
    thieu = df["dung_luong_gb"].isna()
    df.loc[thieu, "dung_luong_gb"] = pd.array([tim_dung_luong(v) for v in df.loc[thieu, cot]], dtype="Float64")
    df.loc[thieu & df["dung_luong_gb"].notna(), "nguon_dung_luong"] = cot
df["dung_luong"] = df["dung_luong_gb"].map(
    lambda x: pd.NA if pd.isna(x) else (f"{int(x) // 1024} TB" if x >= 1024 else f"{int(x)} GB"))

# color
TU_MAU = [("vàng hồng", "Vàng hồng"), ("rose gold", "Vàng hồng"), ("jet black", "Đen bóng - Jet black"),
          ("đen", "Đen"), ("black", "Đen"), ("trắng", "Trắng"), ("white", "Trắng"),
          ("xanh lá", "Xanh lá"), ("xanh", "Xanh dương"), ("blue", "Xanh dương"), ("green", "Xanh lá"),
          ("vàng", "Vàng"), ("gold", "Vàng"), ("xám", "Xám"), ("gray", "Xám"), ("grey", "Xám"),
          ("tím", "Tím"), ("purple", "Tím"), ("đỏ", "Đỏ"), ("red", "Đỏ"), ("cam", "Cam"),
          ("orange", "Cam"), ("hồng", "Hồng"), ("pink", "Hồng"), ("bạc", "Bạc"), ("silver", "Bạc"),
          ("titan", "Titan")]


def tim_mau(tieu_de):
    s = str(tieu_de).lower()
    for tu, mau in TU_MAU:
        if re.search(r"(?<![\w])" + tu + r"(?![\w])", s):
            return mau
    return None


thieu = df["mau"].isna()
df.loc[thieu, "mau"] = [tim_mau(v) for v in df.loc[thieu, "tieu_de"]]

# manual fix, cot = 'loai' -> drop (vd tin ban nhieu may trong mo ta)
df["loai"] = pd.NA
try:
    sua = pd.read_csv(FILE_SUA_TAY)
    for _, r in sua.iterrows():
        df.loc[df["list_id"] == r["list_id"], r["cot"]] = r["gia_tri"]
        if r["cot"] == "dong_may":
            df.loc[df["list_id"] == r["list_id"], "nguon_dong_may"] = "sua_tay"
    print(f"Áp {len(sua)} sửa tay từ {FILE_SUA_TAY}")
except FileNotFoundError:
    print(f"Không có {FILE_SUA_TAY}, bỏ qua bước sửa tay")

# drop rules
NHIEU_MAY = r"\bcombo\b|\bthanh lý\s*\d+|\bnhiều máy\b|(?<![\w])(?:[2-9]|\d{2,})\s*(?:máy|xác|cái|chiếc|em)\b"
quy_tac = [
    ("Máy mới (Mới)", df["tinh_trang"] == "Mới"),
    ("Giá dưới 200k, trên 60 triệu hoặc trống",
     df["gia_ban_dau"].isna() | (df["gia_ban_dau"] < 200_000) | (df["gia_ban_dau"] > 60_000_000)),
    ("Tin nhiều máy", df["tieu_de"].str.lower().str.contains(NHIEU_MAY, regex=True, na=False)),
    ("Dòng khác (không điền được)", df["dong_may"].isna()),
    ("Loại tay (sua_tay.csv)", df["loai"].notna()),
]
bao_cao_loai = []
giu = pd.Series(True, index=df.index)
for ten, dieu_kien in quy_tac:
    bi_loai = giu & dieu_kien
    bao_cao_loai.append((ten, int(bi_loai.sum())))
    giu &= ~dieu_kien

# repost, keep 1st
df["_tieu_de_chuan"] = df["tieu_de"].str.lower().str.replace(r"\s+", " ", regex=True).str.strip()
df = df[giu].sort_values(["thoi_gian_dang", "list_id"])
trung = df.duplicated(["nguoi_ban", "_tieu_de_chuan"], keep="first")
bao_cao_loai.append(("Đăng lại (cùng người bán + tiêu đề)", int(trung.sum())))
df = df[~trung].drop(columns=["_tieu_de_chuan", "loai"])

# split
ngay = df["thoi_gian_dang"].dt.normalize()
df["split"] = pd.NA
df.loc[ngay <= "2026-11-12", "split"] = "train"
df.loc[(ngay >= "2026-11-13") & (ngay <= "2026-11-19"), "split"] = "val"
df.loc[(ngay >= "2026-11-20") & (ngay <= "2026-11-27"), "split"] = "test"

# save
assert df["list_id"].duplicated().sum() == 0, "Có list_id trùng!"
df = df.sort_values("list_id")
df.to_csv(FILE_RA, index=False, encoding="utf-8-sig")

bc_loai = pd.DataFrame(bao_cao_loai, columns=["quy_tac", "so_tin_bi_loai"])
bc_loai.to_csv("bao_cao_loai.csv", index=False, encoding="utf-8-sig")

kiem = ["dong_may", "dung_luong", "mau", "bao_hanh", "tinh", "quan_huyen"]
thieu_truoc = truoc[kiem].replace("Dòng khác", pd.NA).isna().mean() * 100
thieu_sau = df[kiem].isna().mean() * 100
bc_thieu = pd.DataFrame({"truoc_%": thieu_truoc.round(1), "sau_%": thieu_sau.round(1)})
bc_thieu.to_csv("bao_cao_thieu.csv", encoding="utf-8-sig")

print("\nSố tin bị loại:")
print(bc_loai.to_string(index=False))
print("\n% thiếu trước / sau (dòng máy tính cả 'Dòng khác' là thiếu):")
print(bc_thieu.to_string())
print("\nNguồn dòng máy:", df["nguon_dong_may"].value_counts().to_dict())
print("Nguồn dung lượng:", df["nguon_dung_luong"].value_counts().to_dict())
print("\nSplit:", df["split"].value_counts(dropna=False).to_dict())
print(f"\nXong: {len(df)} tin -> {FILE_RA}")
