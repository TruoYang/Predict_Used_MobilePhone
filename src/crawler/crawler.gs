// Chotot tracker - quet tin dien thoai ca nhan moi 30p
// Setup: chay kiemTra -> caiDat -> quet (lan dau), sau do trigger tu chay
// Tin vang 2 lan quet lien tiep => 'đã mua' (thuc ra chi la bien mat, co the do het han / tu go)

const TAB_MOI = 'theo_doi';
const TAB_CU = 'chotot_dienthoai_20261103';
const TAB_NHAT_KY = 'nhat_ky_quet';
const API = 'https://gateway.chotot.com/v1/public/ad-listing';
const SO_LAN_VANG_DE_KET_LUAN = 2;

const COT = [
  'list_id', 'tieu_de', 'gia', 'mo_ta', 'hang', 'dong_may', 'dung_luong', 'mau', 'bao_hanh',
  'tinh_trang', 'tinh', 'quan_huyen', 'thoi_gian_dang', 'so_anh', 'nguoi_ban',
  'so_tin_da_ban_cua_nguoi_ban', 'trang_thai', 'lan_dau_thay', 'lan_cuoi_thay', 'thoi_diem_het',
  'so_gio_ton_tai', 'gia_ban_dau', 'so_lan_doi_gia', 'so_lan_day_tin', 'thoi_gian_day_gan_nhat',
  'so_lan_vang'
];
const C = Object.fromEntries(COT.map((t, i) => [t, i]));

const TINH_TRANG = { 1: 'Mới', 2: 'Đã sử dụng (chưa sửa chữa)', 3: 'Đã sử dụng (qua sửa chữa)' };
// API chi tra ma so, ten hang/mau tra tay tu trang chi tiet (03/11)
const HANG = { 1: 'Apple', 2: 'Samsung', 3: 'Asus', 4: 'Blackberry', 5: 'HTC', 6: 'Huawei', 7: 'Lenovo',
  8: 'LG', 9: 'Mobiistar', 10: 'Nokia thông minh', 11: 'Oppo', 12: 'Vivo', 14: 'Sony', 15: 'Xiaomi',
  16: 'Masstel', 18: 'Nokia phổ thông', 19: 'Meizu', 20: 'Hãng khác', 22: 'Google', 23: 'Mobell',
  24: 'Motorola', 25: 'Razer', 27: 'Philips', 28: 'Sharp', 29: 'OnePlus', 30: 'Vsmart', 31: 'Vertu',
  34: 'Realme', 35: 'Alcatel', 36: 'Aquos', 38: 'Asanzo', 45: 'Fujitsu', 48: 'Itel', 50: 'Kyocera',
  52: 'Meitu', 53: 'Microsoft', 54: 'Mobiado', 55: 'Nubia', 56: 'Obi', 57: 'Oukitel', 58: 'Palm',
  59: 'Pocophone', 60: 'Q Mobile', 62: 'Ulefone', 63: 'Umidigi', 66: 'Tecno', 67: 'ZTE', 71: 'Infinix',
  72: 'Honor', 73: 'Nothing', 75: 'Acer', 77: 'Doogee', 78: 'Oscal' };
const MAU = { 1: 'Đen', 2: 'Trắng', 4: 'Xám', 5: 'Đỏ', 6: 'Xanh dương', 7: 'Vàng', 10: 'Xanh lá',
  12: 'Màu khác', 13: 'Đen bóng - Jet black', 14: 'Vàng hồng', 15: 'Tím', 16: 'Cam' };

const HEADERS = {
  'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
  'Referer': 'https://www.chotot.com/',
};

// f=p: chi lay tin ca nhan, bo f=p se ra toan tin shop
function taoUrl(o, region) {
  let url = API + '?cg=5010&f=p&st=s&limit=50&key_param_included=true&o=' + o;
  if (region) url += '&region_v2=' + region;
  return url;
}

function docJson(res) {
  if (res.getResponseCode() !== 200) throw new Error('HTTP ' + res.getResponseCode());
  return JSON.parse(res.getContentText());
}

// get all ads for 1 region (max 10k, API limit)
function caoMotTruyVan(region) {
  const dau = docJson(UrlFetchApp.fetch(taoUrl(0, region), { headers: HEADERS, muteHttpExceptions: true }));
  let ads = dau.ads || [];
  const tong = Math.min(dau.total || 0, 10000);
  const offsets = [];
  for (let o = 50; o < tong; o += 50) offsets.push(o);
  // fetch 8 trang 1 luc cho nhanh, khong thi qua 6p timeout
  for (let i = 0; i < offsets.length; i += 8) {
    const reqs = offsets.slice(i, i + 8).map(o => ({ url: taoUrl(o, region), headers: HEADERS, muteHttpExceptions: true }));
    UrlFetchApp.fetchAll(reqs).forEach(r => { ads = ads.concat(docJson(r).ads || []); });
    Utilities.sleep(300);
  }
  return ads;
}

// hash seller id, khong luu id that
function bam(s) {
  let h = 0;
  for (const c of String(s)) h = (h * 31 + c.charCodeAt(0)) | 0;
  return (h >>> 0).toString(16);
}

// che sdt trong mo ta
function anSdt(s) {
  return String(s || '').replace(/(\+?84|0)[\s.\-]?\d{2,3}[\s.\-]?\d{3}[\s.\-]?\d{3,4}/g, '[SDT]');
}

function layTab(ten) {
  const ss = SpreadsheetApp.getActive();
  return ss.getSheetByName(ten) || ss.insertSheet(ten);
}

function docBang(sh) {
  const n = sh.getLastRow();
  if (n < 2) return new Map();
  const rows = sh.getRange(2, 1, n - 1, COT.length).getValues();
  return new Map(rows.map(r => [String(r[C.list_id]), r]));
}

// ghi de ca bang 1 lan, khong setValue tung o (cham)
function ghiBang(sh, map) {
  const rows = [...map.values()];
  sh.getRange(1, 1, 1, COT.length).setValues([COT]).setFontWeight('bold');
  sh.setFrozenRows(1);
  if (sh.getLastRow() > 1) sh.getRange(2, 1, sh.getLastRow() - 1, COT.length).clearContent();
  if (rows.length) sh.getRange(2, 1, rows.length, COT.length).setValues(rows);
}

// test xem server Google co goi duoc API khong
function kiemTra() {
  const j = docJson(UrlFetchApp.fetch(taoUrl(0), { headers: HEADERS, muteHttpExceptions: true }));
  Logger.log('Tổng tin: ' + j.total + ' | trang đầu: ' + (j.ads || []).length + ' tin');
}

// chay 1 lan: tao tab theo_doi, copy bang cao 03/11 sang, tao trigger
function caiDat() {
  const sh = layTab(TAB_MOI);
  const data = docBang(sh);

  // copy data cu de khong mat moc 03/11 (chi lam khi tab con trong)
  const cu = SpreadsheetApp.getActive().getSheetByName(TAB_CU);
  if (cu && data.size === 0) {
    const v = cu.getDataRange().getValues();
    const h = Object.fromEntries(v[0].map((t, i) => [t, i]));
    for (const r of v.slice(1)) {
      if (!r[h.list_id]) continue;
      const row = new Array(COT.length).fill('');
      for (const t of ['list_id', 'tieu_de', 'gia', 'mo_ta', 'tinh_trang', 'tinh', 'quan_huyen', 'so_anh', 'nguoi_ban']) {
        if (t in h) row[C[t]] = r[h[t]];
      }
      row[C.hang] = HANG[r[h.hang]] || r[h.hang];
      row[C.so_tin_da_ban_cua_nguoi_ban] = r[h.so_tin_da_ban_cua_nguoi_ban] || 0;
      const dang = new Date(r[h.thoi_gian_dang]);
      const thay = new Date(r[h.thoi_diem_cao]);
      row[C.thoi_gian_dang] = dang;
      row[C.thoi_gian_day_gan_nhat] = dang;
      row[C.lan_dau_thay] = thay;
      row[C.lan_cuoi_thay] = thay;
      row[C.trang_thai] = 'đang rao';
      row[C.gia_ban_dau] = r[h.gia];
      row[C.so_lan_doi_gia] = 0;
      row[C.so_lan_day_tin] = 0;
      row[C.so_lan_vang] = 0;
      data.set(String(r[h.list_id]), row);
    }
    ghiBang(sh, data);
  }

  // quet theo tung tinh vi toan quoc bi chan o 10k
  const regions = [...new Set(caoMotTruyVan('').map(a => a.region_v2).filter(Boolean))];
  PropertiesService.getScriptProperties().setProperty('regions', JSON.stringify(regions));

  // xoa trigger cu truoc, tranh bi chay 2 lan
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'quet').forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('quet').timeBased().everyMinutes(30).create();

  layTab(TAB_NHAT_KY).getRange(1, 1, 1, 6)
    .setValues([['thoi_diem', 'so_tin_thay', 'tin_moi', 'chuyen_sang_da_mua', 'quay_lai_dang_rao', 'tong_dong']]);
  Logger.log('Đã cài đặt: ' + data.size + ' tin từ bảng cũ, ' + regions.length + ' tỉnh, quét mỗi 30 phút.');
}

// trigger goi ham nay moi 30p
function quet() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(10000)) return;  // lan truoc chua xong thi skip
  try {
    const now = new Date();
    const regions = JSON.parse(PropertiesService.getScriptProperties().getProperty('regions') || '[]');
    if (!regions.length) throw new Error('Chưa có danh sách tỉnh, hãy chạy caiDat trước.');

    // crawl het truoc roi moi ghi, loi giua chung thi bang giu nguyen
    const thay = new Map();
    for (const r of regions) for (const a of caoMotTruyVan(r)) thay.set(String(a.list_id), a);

    const sh = layTab(TAB_MOI);
    const data = docBang(sh);
    let moi = 0, daMua = 0, quayLai = 0;

    for (const [id, a] of thay) {
      const p = {};
      (a.params || []).forEach(x => { p[x.id] = x.value; });
      const listTime = new Date(a.list_time);
      let row = data.get(id);
      if (!row) {
        // new ad
        row = new Array(COT.length).fill('');
        row[C.list_id] = a.list_id;
        row[C.thoi_gian_dang] = listTime;
        row[C.thoi_gian_day_gan_nhat] = listTime;
        row[C.lan_dau_thay] = now;
        row[C.gia_ban_dau] = a.price;
        row[C.so_lan_doi_gia] = 0;
        row[C.so_lan_day_tin] = 0;
        data.set(id, row);
        moi++;
      } else {
        if (row[C.gia] !== '' && Number(row[C.gia]) !== Number(a.price)) row[C.so_lan_doi_gia] = Number(row[C.so_lan_doi_gia] || 0) + 1;
        // list_time tang => nguoi ban day tin, giu thoi_gian_dang goc
        const ganNhat = row[C.thoi_gian_day_gan_nhat] ? new Date(row[C.thoi_gian_day_gan_nhat]) : null;
        if (ganNhat && listTime.getTime() > ganNhat.getTime() + 60000) {
          row[C.so_lan_day_tin] = Number(row[C.so_lan_day_tin] || 0) + 1;
          row[C.thoi_gian_day_gan_nhat] = listTime;
        }
        if (row[C.trang_thai] === 'đã mua') { quayLai++; row[C.thoi_diem_het] = ''; }
      }
      row[C.tieu_de] = a.subject;
      row[C.gia] = a.price;
      row[C.mo_ta] = anSdt(a.body);
      row[C.hang] = HANG[a.mobile_brand] || 'Không rõ';
      row[C.dong_may] = p.mobile_model || '';
      row[C.dung_luong] = p.mobile_capacity || '';
      row[C.mau] = MAU[a.mobile_color] || '';
      row[C.bao_hanh] = p.elt_warranty || '';
      row[C.tinh_trang] = TINH_TRANG[a.elt_condition] || '';
      row[C.tinh] = a.region_name;
      row[C.quan_huyen] = a.area_name;
      row[C.so_anh] = a.number_of_images || 0;
      row[C.nguoi_ban] = bam(a.account_oid);
      row[C.so_tin_da_ban_cua_nguoi_ban] = a.sold_ads || 0;
      row[C.trang_thai] = 'đang rao';
      row[C.lan_cuoi_thay] = now;
      row[C.so_lan_vang] = 0;
    }

    // ads not found this round
    for (const [id, row] of data) {
      if (thay.has(id) || row[C.trang_thai] !== 'đang rao') continue;
      row[C.so_lan_vang] = Number(row[C.so_lan_vang] || 0) + 1;
      if (row[C.so_lan_vang] >= SO_LAN_VANG_DE_KET_LUAN) {
        row[C.trang_thai] = 'đã mua';
        row[C.thoi_diem_het] = row[C.lan_cuoi_thay];
        daMua++;
      }
    }

    // so gio ton tai, tin con rao thi tinh den hien tai
    for (const row of data.values()) {
      const dau = row[C.thoi_gian_dang] ? new Date(row[C.thoi_gian_dang]) : null;
      const cuoi = row[C.thoi_diem_het] ? new Date(row[C.thoi_diem_het]) : now;
      row[C.so_gio_ton_tai] = dau ? Math.round((cuoi - dau) / 360000) / 10 : '';
    }

    ghiBang(sh, data);
    layTab(TAB_NHAT_KY).appendRow([now, thay.size, moi, daMua, quayLai, data.size]);
  } finally {
    lock.releaseLock();
  }
}
