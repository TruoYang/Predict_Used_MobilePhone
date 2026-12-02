# T8 bargain cut-offs
# run: python cutoffs.py --du-doan du_doan_tam.csv        (val, chon nguong)
#      python cutoffs.py --du-doan du_doan.csv --test     (5/12, check 1 lan tren test)
import argparse
import json

import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--du-doan", default="du_doan_tam.csv")  # cols: list_id, gia_hop_ly
ap.add_argument("--test", action="store_true")
args = ap.parse_args()

c = pd.read_csv("clean.csv", low_memory=False, usecols=["list_id", "gia_ban_dau", "split"])
d = (c.merge(pd.read_csv(args.du_doan), on="list_id")
      .merge(pd.read_csv("labels.csv"), on="list_id"))
d["gap"] = d["gia_ban_dau"] / d["gia_hop_ly"] - 1

BINS = [-1, -0.3, -0.2, -0.15, -0.1, -0.05, 0, 0.05, 0.1, 0.15, 0.2, 0.3, 100]
NHAN = ["<-30%", "-30..-20%", "-20..-15%", "-15..-10%", "-10..-5%", "-5..0%",
        "0..5%", "5..10%", "10..15%", "15..20%", "20..30%", ">30%"]


def bang(x):
    x = x.assign(nhom=pd.cut(x["gap"], BINS, labels=NHAN))
    return x.groupby("nhom", observed=False)["gone_72h"].agg(so_tin="count", ti_le="mean")


# chon nguong tren val: moi nhom tu nguong tro ra phai lech >= 10 diem so voi tb
if not args.test:
    v = d[d["split"] == "val"]
    tb = v["gone_72h"].mean()
    t = bang(v)
    print(f"Val: {len(v)} tin, gone_72h tb = {tb:.1%}\n")
    print(t.assign(ti_le=t["ti_le"].map("{:.1%}".format)).to_string())

    hoi = None
    for i, cut in enumerate(BINS[1:6], start=1):  # -30%..-5%
        if (t["ti_le"].iloc[:i] >= tb + 0.10).all():
            hoi = cut
    ngao = None
    for i, cut in reversed(list(enumerate(BINS[7:-1], start=7))):  # +30%..+5%
        if (t["ti_le"].iloc[i:] <= tb - 0.10).all():
            ngao = cut

    kq = {"hoi_neu_gap_duoi": hoi, "ngao_neu_gap_tren": ngao, "gone_72h_tb_val": round(tb, 3)}
    json.dump(kq, open("cutoffs.json", "w"), indent=2)
    print(f"\ncutoffs.json: hời nếu giá rao <= {hoi:+.0%} so với giá hợp lý, "
          f"ngáo giá nếu >= {ngao:+.0%}")

# test: dung nguong da chon, khong chinh lai
else:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    k = json.load(open("cutoffs.json"))
    te = d[d["split"] == "test"].copy()
    te["nhan"] = "bình thường"
    te.loc[te["gap"] <= k["hoi_neu_gap_duoi"], "nhan"] = "hời"
    te.loc[te["gap"] >= k["ngao_neu_gap_tren"], "nhan"] = "ngáo giá"
    print(te.groupby("nhan")["gone_72h"].agg(so_tin="count", ti_le="mean").round(3).to_string())

    t = bang(te)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    mau = ["#2e7d32" if b <= k["hoi_neu_gap_duoi"] else "#c62828" if b > k["ngao_neu_gap_tren"]
           else "#9e9e9e" for b in BINS[1:]]
    ax.bar(t.index.astype(str), t["ti_le"] * 100, color=mau)
    ax.axhline(te["gone_72h"].mean() * 100, ls="--", c="k", lw=1, label="trung bình")
    for i, (n, r) in enumerate(zip(t["so_tin"], t["ti_le"])):
        ax.text(i, r * 100 + 1, f"n={n}", ha="center", fontsize=8)
    ax.set_xlabel("Giá rao so với giá hợp lý")
    ax.set_ylabel("% tin biến mất trong 72h")
    ax.set_title("Tập test: tin càng rẻ càng biến mất nhanh")
    ax.legend()
    plt.xticks(rotation=30)
    plt.tight_layout()
    plt.savefig("gone72h_theo_gap_test.png", dpi=150)
    print("-> gone72h_theo_gap_test.png")
