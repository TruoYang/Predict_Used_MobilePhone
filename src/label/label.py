# T5 label gone_72h
import pandas as pd

d = pd.read_csv("clean.csv", low_memory=False,
                parse_dates=["thoi_gian_dang", "lan_cuoi_thay"])
goc = pd.read_csv("theo_doi_20261202.csv", low_memory=False)

# only ads posted 5-27/11 (du 72h theo doi truoc khi chot data)
ngay = d["thoi_gian_dang"].dt.normalize()
d = d[(ngay >= "2026-11-05") & (ngay <= "2026-11-27")].copy()
d = d[~d["het_truoc_quet_dau"]]

d["gone_72h"] = ((d["trang_thai"] == "đã mua") & (d["so_gio_ton_tai"] <= 72)).astype(int)

# gone roi dang lai cung title => chua ban, set 0
def chuan(s):
    return s.str.lower().str.replace(r"\s+", " ", regex=True).str.strip()

goc["tt"] = chuan(goc["tieu_de"])
goc["dang"] = pd.to_datetime(goc["thoi_gian_dang"]) + pd.Timedelta(hours=7)
d["tt"] = chuan(d["tieu_de"])
m = d.loc[d["gone_72h"] == 1, ["list_id", "nguoi_ban", "tt", "lan_cuoi_thay"]].merge(
    goc[["list_id", "nguoi_ban", "tt", "dang"]].rename(columns={"list_id": "id2"}),
    on=["nguoi_ban", "tt"])
dang_lai = m[(m["id2"] != m["list_id"]) & (m["dang"] >= m["lan_cuoi_thay"] - pd.Timedelta(hours=1))]["list_id"].unique()
d.loc[d["list_id"].isin(dang_lai), "gone_72h"] = 0
print(f"Gone roi dang lai: {len(dang_lai)} tin -> 0")

d[["list_id", "gone_72h"]].to_csv("labels.csv", index=False)

# 20 ads de check tay (10 label 1, 10 label 0)
mau = pd.concat([d[d["gone_72h"] == 1].sample(10, random_state=1),
                 d[d["gone_72h"] == 0].sample(10, random_state=1)])
mau[["list_id", "gone_72h", "tieu_de", "gia_ban_dau", "trang_thai", "thoi_gian_dang",
     "lan_cuoi_thay", "so_gio_ton_tai", "so_lan_doi_gia", "split"]].to_csv(
    "kiem_tay_20.csv", index=False, encoding="utf-8-sig")

n1 = d["gone_72h"].sum()
print(f"Tong: {len(d)} tin | gone_72h = 1: {n1} ({n1 / len(d) * 100:.1f}%)")
print(d.groupby("split")["gone_72h"].agg(["count", "sum", "mean"]).round(3))
