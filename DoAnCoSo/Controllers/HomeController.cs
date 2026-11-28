using System.Diagnostics;
using DoAnCoSo.Data;
using DoAnCoSo.Models;
using DoAnCoSo.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace DoAnCoSo.Controllers
{
    /// <summary>
    /// HomeController: Điều hướng trang chủ phía khách hàng (Index), trang Giới thiệu,
    /// và cung cấp trang Dashboard Thống kê tổng quan dành riêng cho Quản trị viên (Admin).
    /// </summary>
    public class HomeController : Controller
    {
        private readonly ApplicationDbContext _context;
        private readonly StorefrontCacheService _cache;

        // DI thông qua Constructor để dùng ApplicationDbContext và StorefrontCacheService
        public HomeController(ApplicationDbContext context, StorefrontCacheService cache)
        {
            _context = context;
            _cache = cache;
        }

        /// <summary>
        /// GET: / (Trang chủ)
        /// Tải danh mục sản phẩm, Lookbook nổi bật, sản phẩm nổi bật/mới nhất và bài viết mới nhất từ cache dùng chung.
        /// </summary>
        public async Task<IActionResult> Index()
        {
            ViewBag.Categories = await _cache.GetCategoriesAsync();
            ViewBag.Lookbooks = await _cache.GetHomeLookbooksAsync();
            var sanPhams = await _cache.GetFeaturedProductsAsync();
            ViewBag.LatestArticles = await _cache.GetLatestArticlesAsync(3);

            return View(sanPhams);
        }

        /// <summary>
        /// GET: /Home/Privacy
        /// Chính sách bảo mật, vận chuyển, đổi trả và điều khoản dịch vụ
        /// </summary>
        public IActionResult Privacy()
        {
            return View();
        }

        /// <summary>
        /// GET: /Home/Error
        /// Trang thông báo lỗi chuẩn Production (không lộ stack trace ra môi trường web)
        /// </summary>
        [ResponseCache(Duration = 0, Location = ResponseCacheLocation.None, NoStore = true)]
        public IActionResult Error()
        {
            return View(new ErrorViewModel
            {
                RequestId = Activity.Current?.Id ?? HttpContext.TraceIdentifier
            });
        }

        /// <summary>
        /// GET: /Home/HttpStatus?code=404
        /// Xử lý các mã lỗi HTTP thân thiện cho trình duyệt, giữ nguyên phản hồi JSON cho API
        /// </summary>
        [ResponseCache(Duration = 0, Location = ResponseCacheLocation.None, NoStore = true)]
        public IActionResult HttpStatus(int code)
        {
            var feature = HttpContext.Features.Get<Microsoft.AspNetCore.Diagnostics.IStatusCodeReExecuteFeature>();
            var originalPath = feature?.OriginalPath ?? string.Empty;

            if (originalPath.StartsWith("/api/", StringComparison.OrdinalIgnoreCase))
            {
                return StatusCode(code, new { success = false, statusCode = code });
            }

            ViewBag.StatusCode = code;
            return View("Error", new ErrorViewModel
            {
                RequestId = Activity.Current?.Id ?? HttpContext.TraceIdentifier
            });
        }

        /// <summary>
        /// GET: /sitemap.xml
        /// Tự động sinh XML Sitemap chuẩn SEO HTTPS cho công cụ tìm kiếm
        /// </summary>
        [HttpGet("/sitemap.xml")]
        [ResponseCache(Duration = 3600)]
        public async Task<IActionResult> SitemapXml()
        {
            var baseUrl = $"{Request.Scheme}://{Request.Host.Value}";
            var sb = new System.Text.StringBuilder();
            sb.AppendLine("<?xml version=\"1.0\" encoding=\"utf-8\"?>");
            sb.AppendLine("<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">");

            void AddUrl(string path, string priority = "0.8", string changefreq = "weekly")
            {
                sb.AppendLine("  <url>");
                sb.AppendLine($"    <loc>{System.Security.SecurityElement.Escape(baseUrl + path)}</loc>");
                sb.AppendLine($"    <changefreq>{changefreq}</changefreq>");
                sb.AppendLine($"    <priority>{priority}</priority>");
                sb.AppendLine("  </url>");
            }

            AddUrl("/", "1.0", "daily");
            AddUrl("/SanPham", "0.9", "daily");
            AddUrl("/Home/GioiThieu", "0.7", "monthly");
            AddUrl("/Home/Privacy", "0.5", "monthly");
            AddUrl("/BaiViet", "0.7", "weekly");

            var productIds = await _context.SanPhams
                .AsNoTracking()
                .Where(s => s.TrangThai == "DangBan" || s.TrangThai == "Đang bán")
                .Select(s => s.MaSanPham)
                .ToListAsync();

            foreach (var id in productIds)
            {
                AddUrl($"/SanPham/Details/{id}", "0.8", "weekly");
            }

            sb.AppendLine("</urlset>");
            return Content(sb.ToString(), "application/xml", System.Text.Encoding.UTF8);
        }

        /// <summary>
        /// GET: /Home/GioiThieu
        /// Hiển thị trang Giới thiệu về cửa hàng thời trang với nội dung động được cấu hình bởi Admin
        /// </summary>
        public async Task<IActionResult> GioiThieu()
        {
            var configs = await _cache.GetConfigsAsync();
            string GetVal(string key, string fallback) =>
                configs.TryGetValue(key, out var val) && !string.IsNullOrEmpty(val) ? val : fallback;

            var model = new CauHinhGioiThieuViewModel
            {
                HeroEyebrow = GetVal("About_Hero_Eyebrow", "Fashion Store — Câu chuyện của chúng tôi"),
                HeroTitle = GetVal("About_Hero_Title", "Về Chúng Tôi"),
                HeroImage = GetVal("About_Hero_Image", "https://pzhiqmhnrmgklkeyxckq.supabase.co/storage/v1/object/public/annguyen/images/store-interior.jpg.jpg"),

                StatProducts = GetVal("About_Stat_Products", "50+"),
                StatCustomers = GetVal("About_Stat_Customers", "10.000+"),
                StatYears = GetVal("About_Stat_Years", "5+"),
                StatProvinces = GetVal("About_Stat_Provinces", "63+"),

                MissionTitle = GetVal("About_Mission_Title", "Thời trang Không giới hạn"),
                MissionP1 = GetVal("About_Mission_P1", "Chúng tôi tin rằng thời trang không chỉ là quần áo — đó là ngôn ngữ của bản sắc. Mỗi sản phẩm được thiết kế với tư duy tối giản nhưng đậm chất cá tính, mang đến sự tự tin cho người mặc trong từng khoảnh khắc của cuộc sống."),
                MissionP2 = GetVal("About_Mission_P2", "Từ những bước chạy bộ buổi sáng đến những buổi tối đô thị sôi động — Fashion Store đồng hành cùng bạn với chất lượng vượt trội và phong cách không bao giờ lỗi thời."),

                StoryTitle = GetVal("About_Story_Title", "Sinh ra từ đam mê thời trang"),
                StoryP1 = GetVal("About_Story_P1", "Khởi đầu từ một cửa hàng nhỏ với ước mơ lớn vào năm 2020, Fashion Store đã vươn mình trở thành một trong những thương hiệu thời trang thể thao được yêu thích nhất tại Việt Nam."),
                StoryP2 = GetVal("About_Story_P2", "Chúng tôi không ngừng tìm kiếm những chất liệu tốt nhất, những thiết kế tinh tế nhất — tất cả vì một mục tiêu duy nhất: mang lại giá trị thực sự cho khách hàng."),
                StoryImage = GetVal("About_Story_Image", "https://pzhiqmhnrmgklkeyxckq.supabase.co/storage/v1/object/public/annguyen/images/store-interior.jpg.jpg"),

                Value1Title = GetVal("About_Value1_Title", "Chất lượng tuyệt đối"),
                Value1Desc = GetVal("About_Value1_Desc", "Mỗi sản phẩm đều trải qua quy trình kiểm định nghiêm ngặt trước khi đến tay khách hàng. Không có chỗ cho sự thỏa hiệp."),

                Value2Title = GetVal("About_Value2_Title", "Thiết kế hiện đại"),
                Value2Desc = GetVal("About_Value2_Desc", "Cập nhật liên tục các xu hướng thời trang quốc tế, dung hòa hoàn hảo với phom dáng và khí hậu Việt Nam."),

                Value3Title = GetVal("About_Value3_Title", "Tận tâm phục vụ"),
                Value3Desc = GetVal("About_Value3_Desc", "Khách hàng là trung tâm của mọi quyết định. Chính sách đổi trả linh hoạt và hỗ trợ tư vấn 24/7.")
            };

            return View(model);
        }

        /// <summary>
        /// GET: /Home/Dashboard (Dành riêng cho Admin)
        /// Tính toán toàn bộ số liệu KPI, cơ cấu thanh toán, top sản phẩm và đơn hàng mới nhất bằng truy vấn AsNoTracking.
        /// </summary>
        [HttpGet]
        public async Task<IActionResult> Dashboard()
        {
            var vaiTro = HttpContext.Session.GetString("VaiTro");
            if (vaiTro != "Quản trị viên")
            {
                return RedirectToAction("Login", "Auth");
            }

            var orderStats = await _context.DonHangs
                .AsNoTracking()
                .GroupBy(o => new { o.TrangThaiDonHang, o.TrangThaiThanhToan, o.PhuongThucThanhToan })
                .Select(g => new
                {
                    g.Key.TrangThaiDonHang,
                    g.Key.TrangThaiThanhToan,
                    g.Key.PhuongThucThanhToan,
                    Count = g.Count(),
                    Total = g.Sum(x => x.TongTien)
                })
                .ToListAsync();

            decimal totalRevenue = orderStats
                .Where(x => x.TrangThaiDonHang == "Hoàn thành" || x.TrangThaiThanhToan == "Đã thanh toán")
                .Sum(x => x.Total);
            decimal allOrdersValue = orderStats.Sum(x => x.Total);
            decimal displayRevenue = totalRevenue > 0 ? totalRevenue : allOrdersValue;
            int totalOrdersCount = orderStats.Sum(x => x.Count);
            int pendingCount = orderStats.Where(x => x.TrangThaiDonHang == "Chờ xác nhận").Sum(x => x.Count);
            decimal avgOrderValue = totalOrdersCount > 0 ? displayRevenue / totalOrdersCount : 0m;

            decimal codTotal = orderStats
                .Where(p => string.IsNullOrEmpty(p.PhuongThucThanhToan) || p.PhuongThucThanhToan.Equals("COD", StringComparison.OrdinalIgnoreCase))
                .Sum(p => p.Total);
            int codCount = orderStats
                .Where(p => string.IsNullOrEmpty(p.PhuongThucThanhToan) || p.PhuongThucThanhToan.Equals("COD", StringComparison.OrdinalIgnoreCase))
                .Sum(p => p.Count);
            decimal sepayTotal = orderStats
                .Where(p => p.PhuongThucThanhToan != null && (p.PhuongThucThanhToan.Contains("ChuyenKhoan") || p.PhuongThucThanhToan.Contains("SePay")))
                .Sum(p => p.Total);
            int sepayCount = orderStats
                .Where(p => p.PhuongThucThanhToan != null && (p.PhuongThucThanhToan.Contains("ChuyenKhoan") || p.PhuongThucThanhToan.Contains("SePay")))
                .Sum(p => p.Count);

            decimal calcBaseTotal = (codTotal + sepayTotal) > 0 ? (codTotal + sepayTotal) : 1m;
            int codPercent = (int)Math.Round((codTotal / calcBaseTotal) * 100);
            int sepayPercent = 100 - codPercent;

            int totalProductsCount = await _context.SanPhams.AsNoTracking().CountAsync();
            int totalVariantsCount = await _context.BienTheSanPhams.AsNoTracking().CountAsync();
            int totalCategoriesCount = await _context.LoaiSanPhams.AsNoTracking().CountAsync();
            int totalStockCount = await _context.KhoHangs.AsNoTracking().SumAsync(k => (int?)k.SoLuongTon) ?? 0;
            int uniqueCustomersCount = await _context.DonHangs.AsNoTracking().Select(o => o.MaNguoiDung).Distinct().CountAsync();

            var userStats = await _context.NguoiDungs
                .AsNoTracking()
                .GroupBy(_ => 1)
                .Select(g => new { Count = g.Count(), Points = g.Sum(u => (int?)u.DiemTichLuy) ?? 0 })
                .FirstOrDefaultAsync();

            int totalCollectionsCount = await _context.BoSuuTaps.AsNoTracking().CountAsync();
            int totalPinsCount = await _context.DiemGhimBoSuuTaps.AsNoTracking().CountAsync();

            var top5Products = await _context.SanPhams
                .AsNoTracking()
                .Include(p => p.LoaiSanPham)
                .Include(p => p.BienTheSanPhams)
                .AsSplitQuery()
                .OrderByDescending(p => p.IsNoiBat)
                .ThenByDescending(p => p.MaSanPham)
                .Take(5)
                .ToListAsync();

            var top5Ids = top5Products.Select(p => p.MaSanPham).ToList();
            var soldByProduct = top5Ids.Count > 0
                ? await _context.ChiTietDonHangs
                    .AsNoTracking()
                    .Where(d => d.BienTheSanPham != null && top5Ids.Contains(d.BienTheSanPham.MaSanPham))
                    .GroupBy(d => d.BienTheSanPham!.MaSanPham)
                    .Select(g => new ProductSalesMetric
                    {
                        MaSanPham = g.Key,
                        TotalSold = g.Sum(x => x.SoLuong),
                        Revenue = g.Sum(x => x.SoLuong * x.DonGia)
                    })
                    .ToDictionaryAsync(x => x.MaSanPham)
                : new Dictionary<int, ProductSalesMetric>();

            var recentOrders = await _context.DonHangs
                .AsNoTracking()
                .Include(o => o.NguoiDung)
                .OrderByDescending(o => o.NgayDat)
                .Take(5)
                .ToListAsync();

            var vm = new AdminDashboardViewModel
            {
                DisplayRevenue = displayRevenue,
                AvgOrderValue = avgOrderValue,
                TotalOrdersCount = totalOrdersCount,
                PendingCount = pendingCount,
                CodTotal = codTotal,
                CodCount = codCount,
                CodPercent = codPercent,
                SepayTotal = sepayTotal,
                SepayCount = sepayCount,
                SepayPercent = sepayPercent,
                TotalProductsCount = totalProductsCount,
                TotalVariantsCount = totalVariantsCount,
                TotalCategoriesCount = totalCategoriesCount,
                TotalStockCount = totalStockCount,
                UniqueCustomersCount = uniqueCustomersCount,
                TotalAccountsCount = userStats?.Count ?? 0,
                TotalPointsCount = userStats?.Points ?? 0,
                TotalCollectionsCount = totalCollectionsCount,
                TotalPinsCount = totalPinsCount,
                Top5Products = top5Products,
                SoldByProduct = soldByProduct,
                RecentOrders = recentOrders
            };

            return View(vm);
        }

        /// <summary>
        /// GET: /Home/ExportDoanhThuExcel
        /// Xuất báo cáo doanh thu kế toán theo 12 tháng ra Excel (.xlsx)
        /// </summary>
        [HttpGet]
        public async Task<IActionResult> ExportDoanhThuExcel()
        {
            var vaiTro = HttpContext.Session.GetString("VaiTro");
            if (vaiTro != "Quản trị viên") return RedirectToAction("Login", "Auth");

            OfficeOpenXml.ExcelPackage.License.SetNonCommercialPersonal("FASHION STORE Admin");

            var currentYear = DateTime.Now.Year;
            var monthlyStats = await _context.DonHangs
                .AsNoTracking()
                .Where(o => o.NgayDat.Year == currentYear && (o.TrangThaiDonHang == "Hoàn thành" || o.TrangThaiThanhToan == "Đã thanh toán"))
                .GroupBy(o => o.NgayDat.Month)
                .Select(g => new { Month = g.Key, Count = g.Count(), Revenue = g.Sum(o => o.TongTien) })
                .ToDictionaryAsync(x => x.Month);

            using var package = new OfficeOpenXml.ExcelPackage();

            // Sheet 1: Doanh thu theo tháng
            var wsMonth = package.Workbook.Worksheets.Add("DoanhThuThang");
            wsMonth.Cells[1, 1].Value = "Tháng";
            wsMonth.Cells[1, 2].Value = "Số Đơn Hoàn Tất";
            wsMonth.Cells[1, 3].Value = "Tổng Doanh Thu (₫)";
            wsMonth.Cells[1, 4].Value = "Giá Trị Đơn Trung Bình (₫)";

            using (var range = wsMonth.Cells[1, 1, 1, 4])
            {
                range.Style.Font.Bold = true;
                range.Style.Fill.PatternType = OfficeOpenXml.Style.ExcelFillStyle.Solid;
                range.Style.Fill.BackgroundColor.SetColor(System.Drawing.Color.FromArgb(30, 41, 59));
                range.Style.Font.Color.SetColor(System.Drawing.Color.White);
                range.Style.HorizontalAlignment = OfficeOpenXml.Style.ExcelHorizontalAlignment.Center;
            }

            int mRow = 2;
            for (int m = 1; m <= 12; m++)
            {
                var stat = monthlyStats.GetValueOrDefault(m);
                decimal rev = stat?.Revenue ?? 0m;
                int count = stat?.Count ?? 0;
                decimal aov = count > 0 ? rev / count : 0m;

                wsMonth.Cells[mRow, 1].Value = $"Tháng {m:D2}/{currentYear}";
                wsMonth.Cells[mRow, 2].Value = count;
                wsMonth.Cells[mRow, 3].Value = rev;
                wsMonth.Cells[mRow, 3].Style.Numberformat.Format = "#,##0";
                wsMonth.Cells[mRow, 4].Value = aov;
                wsMonth.Cells[mRow, 4].Style.Numberformat.Format = "#,##0";
                mRow++;
            }
            wsMonth.Cells[wsMonth.Dimension.Address].AutoFitColumns();

            var fileContents = package.GetAsByteArray();
            return File(fileContents, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", $"BaoCao_DoanhThu_{currentYear}_{DateTime.Now:yyyyMMdd_HHmmss}.xlsx");
        }
    }
}