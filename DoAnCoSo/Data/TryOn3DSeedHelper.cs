using System.Globalization;
using System.Text;
using DoAnCoSo.Models;
using Microsoft.EntityFrameworkCore;

namespace DoAnCoSo.Data
{
    public static class TryOn3DSeedHelper
    {
        public static string NormalizeVi(string? input)
        {
            if (string.IsNullOrWhiteSpace(input)) return string.Empty;
            var norm = input.Trim().ToLowerInvariant().Replace('đ', 'd').Normalize(NormalizationForm.FormD);
            var sb = new StringBuilder(norm.Length);
            foreach (var c in norm)
                if (CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark) sb.Append(c);
            return sb.ToString().Normalize(NormalizationForm.FormC);
        }

        public static (bool Allow3D, string? Slot, string? Mesh, string Fabric, string Fit, decimal Stretch) Classify(string? name, string? category, string? desc = null)
        {
            var text = $"{NormalizeVi(category)} {NormalizeVi(name)}";
            var full = $"{text} {NormalizeVi(desc)}";

            string[] accessories = { "tui xach", "balo", "vi da", "that lung", "day nit", "day lung", "kinh", "mu ", "non ", "giay", "dep", "sandal", "sneaker", "tat ", "vo ", "trang suc", "vong ", "day chuyen", "nhan ", "nuoc hoa", "khan ", "ca vat", "do lot", "boxer" };
            if (accessories.Any(k => text.Contains(k))) return (false, null, null, "cotton", "regular", 0m);

            string fit = (full.Contains("oversize") || full.Contains("form rong") || full.Contains("baggy") || full.Contains("boxy")) ? "oversize"
                       : (full.Contains("slim") || full.Contains("om sat") || full.Contains("body") || full.Contains("skinny")) ? "slim" : "regular";

            string? fab = (full.Contains("lua") || full.Contains("silk") || full.Contains("satin") || full.Contains("voan")) ? "silk"
                        : (full.Contains("da ") || full.Contains("leather")) ? "leather"
                        : (full.Contains("jean") || full.Contains("denim") || full.Contains("bo ")) ? "denim"
                        : (full.Contains("len") || full.Contains("wool") || full.Contains("ni ") || full.Contains("ao ni") || full.Contains("fleece")) ? "wool" : null;

            if (text.Contains("dam") || text.Contains("vay lien") || text.Contains("dress") || text.Contains("jumpsuit") || text.Contains("ao dai"))
                return (true, "full_body", "Full_Dress", fab ?? "silk", fit, 4.0m);
            if (text.Contains("short") || text.Contains("quan dui") || text.Contains("quan ngo") || text.Contains("sooc"))
                return (true, "bottom", "Bottom_Shorts", fab ?? "cotton", fit, 4.5m);
            if ((text.Contains("jean") || text.Contains("denim") || text.Contains("quan bo")) && !text.Contains("ao khoac") && !text.Contains("ao so mi"))
                return (true, "bottom", "Bottom_Jeans", "denim", fit, 3.0m);
            if (text.Contains("quan") || text.Contains("kaki") || text.Contains("trousers") || text.Contains("jogger") || text.Contains("ong rong") || text.Contains("chan vay") || text.Contains("skirt"))
                return (true, "bottom", "Bottom_Trousers", fab ?? "cotton", fit, 4.5m);
            if (text.Contains("hoodie") || text.Contains("sweater") || text.Contains("khoac") || text.Contains("jacket") || text.Contains("cardigan") || text.Contains("bomber") || text.Contains("ao ni") || text.Contains("len"))
                return (true, "top", "Top_Hoodie", fab ?? "wool", fit == "regular" ? "oversize" : fit, 6.0m);
            if ((text.Contains("so mi") || text.Contains("shirt") || text.Contains("blazer") || text.Contains("vest")) && !text.Contains("t-shirt") && !text.Contains("tshirt"))
                return (true, "top", "Top_Shirt", fab ?? "cotton", fit, 2.5m);
            if (text.Contains("polo"))
                return (true, "top", "Top_Polo", fab ?? "cotton", fit, 6.5m);

            return (true, "top", "Top_TShirt", fab ?? "cotton", fit, 8.0m);
        }

        public static string ResolveHex(string? colorName, string? productName = null)
        {
            var map = new (string K, string V)[] {
                ("trang kem","#F5F2EB"),("trang","#F8FAFC"),("white","#F8FAFC"),("xanh jean","#3B6EA5"),("denim","#3B6EA5"),
                ("den","#18181B"),("black","#18181B"),("xanh navy","#1E3A5F"),("navy","#1E3A5F"),("xanh than","#1B2A4A"),
                ("xanh duong","#2563EB"),("xanh baby","#93C5FD"),("xanh reu","#3F6212"),("olive","#4D7C0F"),("xanh la","#15803D"),
                ("do do","#7F1D1D"),("burgundy","#7F1D1D"),("do","#DC2626"),("hong","#EC4899"),("nau bo","#9A5B25"),("nau","#6B4423"),
                ("be","#E8DCC4"),("beige","#E8DCC4"),("kem","#EFE6D5"),("xam","#94A3B8"),("ghi","#94A3B8"),("vang","#EAB308"),("cam","#EA580C"),("tim","#7C3AED")
            };

            var c = NormalizeVi(colorName);
            if (!string.IsNullOrWhiteSpace(c) && c != "mac dinh")
            {
                foreach (var (k, v) in map) if (c.Contains(k)) return v;
            }

            var p = NormalizeVi(productName);
            if (!string.IsNullOrWhiteSpace(p))
            {
                foreach (var (k, v) in map) if (p.Contains(k)) return v;
                if (p.Contains("hoodie") || p.Contains("ni ") || p.Contains("sweater")) return "#94A3B8";
                if (p.Contains("jean") || p.Contains("denim")) return "#3B6EA5";
                if (p.Contains("blazer") || p.Contains("vest")) return "#1E293B";
                if (p.Contains("dam") || p.Contains("vay")) return "#E8DCC4";
            }

            return "#CBD5E1";
        }

        public static string? ResolveDefaultFabricTexture(string? fabric, string? meshCode, string? name)
        {
            var n = NormalizeVi(name);
            if (n.Contains("ke") || n.Contains("caro") || n.Contains("soc")) return "/textures/fabrics/plaid_check.svg";
            if (n.Contains("hoa") || n.Contains("floral")) return "/textures/fabrics/silk_floral.svg";
            if (n.Contains("street") || n.Contains("brave") || n.Contains("graphic")) return "/textures/fabrics/streetwear_graphic.svg";

            return meshCode switch
            {
                "Top_Polo" => "/textures/fabrics/polo_pique.svg",
                "Bottom_Jeans" => "/textures/fabrics/denim_blue.svg",
                "Top_Hoodie" => "/textures/fabrics/wool_knit.svg",
                _ => fabric switch
                {
                    "denim" => "/textures/fabrics/denim_dark.svg",
                    "wool" => "/textures/fabrics/wool_knit.svg",
                    "silk" => "/textures/fabrics/silk_floral.svg",
                    _ => "/textures/fabrics/cotton_weave.svg"
                }
            };
        }

        public static (decimal Shoulder, decimal Chest, decimal Waist, decimal Hip, decimal Length) GetSizeMeasurements(
            string sizeCode, string slot, string fit)
        {
            decimal ease = fit switch
            {
                "slim" => 4.0m,
                "oversize" => 14.0m,
                _ => 8.0m
            };

            // Chuẩn hóa size số (quần 28-36) hoặc size chữ (S/M/L/XL/XXL)
            var s = (sizeCode ?? "M").Trim().ToUpperInvariant();
            (decimal BaseShoulder, decimal BaseChest, decimal BaseWaist, decimal BaseHip, decimal BaseLenTop, decimal BaseLenBot) = s switch
            {
                "XS" or "27" or "28" => (40m, 86m, 70m, 88m, 65m, 96m),
                "S" or "29" => (42m, 90m, 74m, 92m, 67m, 98m),
                "M" or "30" => (44m, 96m, 79m, 96m, 69m, 100m),
                "L" or "31" or "32" => (46m, 102m, 85m, 102m, 71m, 102m),
                "XL" or "33" or "34" => (48m, 108m, 91m, 108m, 73m, 104m),
                "XXL" or "2XL" or "36" => (50m, 114m, 97m, 114m, 75m, 105m),
                _ => (44m, 96m, 79m, 96m, 69m, 100m)
            };

            if (slot == "bottom")
            {
                decimal len = BaseLenBot;
                return (0m, 0m, BaseWaist + ease * 0.55m, BaseHip + ease * 0.70m, len);
            }
            if (slot == "full_body")
            {
                return (BaseShoulder + ease * 0.20m, BaseChest + ease, BaseWaist + ease * 0.85m, BaseHip + ease * 1.1m, BaseLenTop + 34m);
            }
            return (BaseShoulder + ease * 0.25m, BaseChest + ease, BaseWaist + ease * 0.90m, 0m, BaseLenTop);
        }

        public static void EnsureTryOn3DData(ApplicationDbContext context, bool resyncMisclassified = false)
        {
            const string resyncMarkerKey = "TryOn3D_SeedResynced_v4";
            bool runOneTimeResync = false;
            if (resyncMisclassified)
            {
                runOneTimeResync = !context.CauHinhHeThongs.AsNoTracking().Any(c => c.Key == resyncMarkerKey);
            }

            // 1. Phân loại 3D cho tất cả SanPham chưa có MaPhoi3D (chỉ re-sync các sản phẩm chưa có CustomGlbUrl đúng 1 lần theo marker)
            var products = context.SanPhams
                .Include(s => s.LoaiSanPham)
                .Include(s => s.BienTheSanPhams)
                .ToList();

            bool changed = false;
            foreach (var sp in products)
            {
                bool needsInitial = string.IsNullOrWhiteSpace(sp.MaPhoi3D) && sp.ChoPhepThu3D && string.IsNullOrWhiteSpace(sp.CustomGlbUrl);
                bool canResync = runOneTimeResync && sp.ChoPhepThu3D && string.IsNullOrWhiteSpace(sp.CustomGlbUrl);
                if (!needsInitial && !canResync) continue;

                var (allow, slot, mesh, fabric, fit, stretch) = Classify(sp.TenSanPham, sp.LoaiSanPham?.TenLoaiSanPham, sp.MoTa);
                if (needsInitial)
                {
                    sp.ChoPhepThu3D = allow;
                    sp.ViTriMac3D = slot;
                    sp.MaPhoi3D = mesh;
                    sp.ChatLieuVai3D = fabric;
                    sp.FormDang3D = fit;
                    sp.DoCoGianVai = stretch;
                    changed = true;
                }
                else if (canResync && allow && (sp.ViTriMac3D != slot || sp.MaPhoi3D != mesh))
                {
                    sp.ViTriMac3D = slot;
                    sp.MaPhoi3D = mesh;
                    sp.ChatLieuVai3D = fabric;
                    sp.FormDang3D = fit;
                    sp.DoCoGianVai = stretch;
                    changed = true;
                }
            }

            if (runOneTimeResync)
            {
                context.CauHinhHeThongs.Add(new CauHinhHeThong
                {
                    Key = resyncMarkerKey,
                    Value = DateTime.Now.ToString("O"),
                    Description = "Đánh dấu đã đồng bộ phân loại 3D Giai đoạn 4, không ghi đè chỉnh sửa Admin"
                });
                changed = true;
            }

            if (changed)
            {
                context.SaveChanges();
                changed = false;
            }

            // 2. Tự động gán MaMauHex và AnhTextureVaiUrl cho các biến thể
            var variants = context.BienTheSanPhams
                .Include(b => b.SanPham)
                .ToList();

            foreach (var bt in variants)
            {
                if (string.IsNullOrWhiteSpace(bt.MaMauHex) || bt.MaMauHex == "#CBD5E1")
                {
                    var resolved = ResolveHex(bt.MauSac, bt.SanPham?.TenSanPham);
                    if (resolved != bt.MaMauHex)
                    {
                        bt.MaMauHex = resolved;
                        changed = true;
                    }
                }
                if (string.IsNullOrWhiteSpace(bt.AnhTextureVaiUrl) && bt.SanPham != null && bt.SanPham.ChoPhepThu3D)
                {
                    bt.AnhTextureVaiUrl = ResolveDefaultFabricTexture(bt.SanPham.ChatLieuVai3D, bt.SanPham.MaPhoi3D, bt.SanPham.TenSanPham);
                    changed = true;
                }
            }
            if (changed)
            {
                context.SaveChanges();
                changed = false;
            }

            // 3. Điền thông số cm thực tế cho GoiYKichCos (hàng có sẵn chưa có cm + seed 4 mốc S/M/L/XL cho sản phẩm cho phép thử 3D)
            var existingSizeRows = context.GoiYKichCos
                .Include(g => g.BienTheSanPham)
                .ThenInclude(b => b!.SanPham)
                .ToList();

            foreach (var row in existingSizeRows)
            {
                var sp = row.SanPham ?? row.BienTheSanPham?.SanPham;
                if (sp == null) continue;
                if (!row.MaSanPham.HasValue)
                {
                    row.MaSanPham = sp.MaSanPham;
                    changed = true;
                }
                if (!row.VongEoTrangPhucCm.HasValue && !row.VongNgucTrangPhucCm.HasValue)
                {
                    var sz = string.IsNullOrWhiteSpace(row.KichCoGoiY) ? (row.BienTheSanPham?.KichCo ?? "M") : row.KichCoGoiY;
                    var slot = sp.ViTriMac3D ?? "top";
                    var fit = sp.FormDang3D ?? "regular";
                    var m = GetSizeMeasurements(sz, slot, fit);
                    row.RongVaiTrangPhucCm = m.Shoulder > 0 ? m.Shoulder : null;
                    row.VongNgucTrangPhucCm = m.Chest > 0 ? m.Chest : null;
                    row.VongEoTrangPhucCm = m.Waist > 0 ? m.Waist : null;
                    row.VongHongTrangPhucCm = m.Hip > 0 ? m.Hip : null;
                    row.ChieuDaiTrangPhucCm = m.Length > 0 ? m.Length : null;
                    changed = true;
                }
            }
            if (changed)
            {
                context.SaveChanges();
                changed = false;
            }

            // Seed đủ 4 mốc S/M/L/XL (cùng mọi size hiện có của biến thể) cho từng SanPham ChoPhepThu3D
            var stdSizes = new[] { "S", "M", "L", "XL" };
            var rowsByProduct = existingSizeRows
                .Where(r => r.MaSanPham.HasValue)
                .GroupBy(r => r.MaSanPham!.Value)
                .ToDictionary(g => g.Key, g => g.Select(x => x.KichCoGoiY.Trim().ToUpperInvariant()).ToHashSet());

            foreach (var sp in products.Where(p => p.ChoPhepThu3D))
            {
                var existingSet = rowsByProduct.GetValueOrDefault(sp.MaSanPham) ?? new HashSet<string>();
                var targetSizes = new List<string>(stdSizes);
                if (sp.BienTheSanPhams != null)
                {
                    foreach (var bt in sp.BienTheSanPhams)
                    {
                        var code = bt.KichCo?.Trim();
                        if (!string.IsNullOrEmpty(code) && !targetSizes.Contains(code, StringComparer.OrdinalIgnoreCase))
                        {
                            targetSizes.Add(code);
                        }
                    }
                }

                var slot = sp.ViTriMac3D ?? "top";
                var fit = sp.FormDang3D ?? "regular";
                foreach (var sz in targetSizes)
                {
                    if (existingSet.Contains(sz.ToUpperInvariant())) continue;

                    var matchingBt = sp.BienTheSanPhams?.FirstOrDefault(b => b.KichCo.Trim().Equals(sz, StringComparison.OrdinalIgnoreCase));
                    var m = GetSizeMeasurements(sz, slot, fit);
                    context.GoiYKichCos.Add(new GoiYKichCo
                    {
                        MaNguoiDung = null,
                        MaSanPham = sp.MaSanPham,
                        MaBienThe = matchingBt?.MaBienThe,
                        KichCoGoiY = sz,
                        LyDoGoiY = $"Thông số chuẩn 3D ({fit})",
                        ThoiGianGoiY = DateTime.Now,
                        RongVaiTrangPhucCm = m.Shoulder > 0 ? m.Shoulder : null,
                        VongNgucTrangPhucCm = m.Chest > 0 ? m.Chest : null,
                        VongEoTrangPhucCm = m.Waist > 0 ? m.Waist : null,
                        VongHongTrangPhucCm = m.Hip > 0 ? m.Hip : null,
                        ChieuDaiTrangPhucCm = m.Length > 0 ? m.Length : null
                    });
                    existingSet.Add(sz.ToUpperInvariant());
                    changed = true;
                }
            }
            if (changed)
            {
                context.SaveChanges();
            }
        }
    }
}
