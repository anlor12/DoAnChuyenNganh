using System.Text.RegularExpressions;
using DoAnCoSo.Data;
using DoAnCoSo.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Caching.Memory;

namespace DoAnCoSo.Services
{
    public record AdminSidebarCounts(int PendingOrders, int TotalProds, int TotalAccounts, int TotalUsers);

    /// <summary>
    /// Dịch vụ cache & truy vấn dùng chung cho toàn bộ Storefront và Admin Layout,
    /// giúp tái sử dụng truy vấn chuẩn hóa (AsNoTracking / AsSplitQuery) và giảm tải lặp lại lên CSDL.
    /// </summary>
    public class StorefrontCacheService
    {
        private readonly ApplicationDbContext _context;
        private readonly IMemoryCache _cache;

        private const string CategoriesKey = "storefront:categories";
        private const string CategoryTreeKey = "storefront:category_tree";
        private const string ConfigsKey = "storefront:configs";
        private const string HomeLookbooksKey = "storefront:home_lookbooks";
        private const string FeaturedProductsKey = "storefront:featured_products";
        private const string LatestArticlesPrefix = "storefront:latest_articles:";
        private const string AdminSidebarCountsKey = "admin:sidebar_counts";
        public const string TryOn3DCatalogKey = "storefront:tryon3d_catalog";

        public StorefrontCacheService(ApplicationDbContext context, IMemoryCache cache)
        {
            _context = context;
            _cache = cache;
        }

        public async Task<List<LoaiSanPham>> GetCategoriesAsync()
        {
            var result = await _cache.GetOrCreateAsync(CategoriesKey, async entry =>
            {
                entry.AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(10);
                return await _context.LoaiSanPhams
                    .AsNoTracking()
                    .OrderBy(x => x.MaLoaiSanPham)
                    .ToListAsync();
            });
            return result ?? new List<LoaiSanPham>();
        }

        public async Task<List<LoaiSanPham>> GetCategoryTreeAsync()
        {
            var result = await _cache.GetOrCreateAsync(CategoryTreeKey, async entry =>
            {
                entry.AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(10);
                return await _context.LoaiSanPhams
                    .AsNoTracking()
                    .Include(l => l.LoaiCha)
                    .Include(l => l.LoaiCons)
                    .AsSplitQuery()
                    .OrderBy(l => l.MaLoaiCha.HasValue ? 1 : 0)
                    .ThenBy(l => l.TenLoaiSanPham)
                    .ToListAsync();
            });
            return result ?? new List<LoaiSanPham>();
        }

        public async Task<Dictionary<string, string>> GetConfigsAsync()
        {
            var result = await _cache.GetOrCreateAsync(ConfigsKey, async entry =>
            {
                entry.AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(10);
                var items = await _context.CauHinhHeThongs
                    .AsNoTracking()
                    .ToListAsync();

                var dict = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
                foreach (var item in items)
                {
                    if (!string.IsNullOrEmpty(item.Key))
                    {
                        dict[item.Key] = item.Value ?? string.Empty;
                    }
                }
                return dict;
            });
            return result ?? new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        }

        public async Task<string> GetZaloLinkAsync()
        {
            var configs = await GetConfigsAsync();
            var zaloLink = configs.TryGetValue("Zalo_Link", out var val) && !string.IsNullOrWhiteSpace(val)
                ? val.Trim()
                : "https://zalo.me/0901234567";

            if (!zaloLink.StartsWith("http", StringComparison.OrdinalIgnoreCase) && Regex.IsMatch(zaloLink, @"^[0-9]+$"))
            {
                zaloLink = "https://zalo.me/" + zaloLink;
            }

            return zaloLink;
        }

        public async Task<List<BoSuuTap>> GetHomeLookbooksAsync()
        {
            var result = await _cache.GetOrCreateAsync(HomeLookbooksKey, async entry =>
            {
                entry.AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(5);
                return await _context.BoSuuTaps
                    .AsNoTracking()
                    .Include(s => s.DiemGhimBoSuuTaps!)
                        .ThenInclude(h => h.SanPham)
                    .AsSplitQuery()
                    .OrderBy(s => s.MaBoSuuTap)
                    .ToListAsync();
            });
            return result ?? new List<BoSuuTap>();
        }

        public async Task<List<SanPham>> GetFeaturedProductsAsync()
        {
            var result = await _cache.GetOrCreateAsync(FeaturedProductsKey, async entry =>
            {
                entry.AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(3);
                var featured = await _context.SanPhams
                    .AsNoTracking()
                    .Where(s => s.IsNoiBat && (s.TrangThai == "DangBan" || s.TrangThai == "Đang bán"))
                    .Include(s => s.LoaiSanPham)
                    .Include(s => s.BienTheSanPhams)
                    .AsSplitQuery()
                    .OrderByDescending(s => s.MaSanPham)
                    .Take(8)
                    .ToListAsync();

                if (featured.Count == 0)
                {
                    featured = await _context.SanPhams
                        .AsNoTracking()
                        .Where(s => s.TrangThai == "DangBan" || s.TrangThai == "Đang bán")
                        .Include(s => s.LoaiSanPham)
                        .Include(s => s.BienTheSanPhams)
                        .AsSplitQuery()
                        .OrderByDescending(s => s.MaSanPham)
                        .Take(8)
                        .ToListAsync();
                }

                return featured;
            });
            return result ?? new List<SanPham>();
        }

        public async Task<List<BaiViet>> GetLatestArticlesAsync(int take = 3)
        {
            var key = $"{LatestArticlesPrefix}{take}";
            var result = await _cache.GetOrCreateAsync(key, async entry =>
            {
                entry.AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(5);
                return await _context.BaiViets
                    .AsNoTracking()
                    .Where(b => b.TrangThai)
                    .OrderByDescending(b => b.NgayTao)
                    .Take(take)
                    .ToListAsync();
            });
            return result ?? new List<BaiViet>();
        }

        public async Task<int> GetCartCountAsync(string? username)
        {
            if (string.IsNullOrEmpty(username))
            {
                return 0;
            }

            return await _context.ChiTietGioHangs
                .AsNoTracking()
                .Where(c => c.GioHang != null
                         && c.GioHang.NguoiDung != null
                         && c.GioHang.NguoiDung.TaiKhoan != null
                         && c.GioHang.NguoiDung.TaiKhoan.TenDangNhap == username)
                .SumAsync(c => (int?)c.SoLuong) ?? 0;
        }

        public async Task<AdminSidebarCounts> GetAdminSidebarCountsAsync()
        {
            var result = await _cache.GetOrCreateAsync(AdminSidebarCountsKey, async entry =>
            {
                entry.AbsoluteExpirationRelativeToNow = TimeSpan.FromSeconds(20);
                int pendingOrders = await _context.DonHangs.AsNoTracking().CountAsync(o => o.TrangThaiDonHang == "Chờ xác nhận");
                int totalProds = await _context.SanPhams.AsNoTracking().CountAsync();
                int totalAccounts = await _context.TaiKhoans.AsNoTracking().CountAsync();
                int totalUsers = await _context.NguoiDungs.AsNoTracking().CountAsync();
                return new AdminSidebarCounts(pendingOrders, totalProds, totalAccounts, totalUsers);
            });
            return result ?? new AdminSidebarCounts(0, 0, 0, 0);
        }

        public void InvalidateCatalog()
        {
            _cache.Remove(CategoriesKey);
            _cache.Remove(CategoryTreeKey);
            _cache.Remove(FeaturedProductsKey);
            _cache.Remove(TryOn3DCatalogKey);
        }

        public void InvalidateConfigs()
        {
            _cache.Remove(ConfigsKey);
        }

        public void InvalidateContent()
        {
            _cache.Remove(HomeLookbooksKey);
            _cache.Remove($"{LatestArticlesPrefix}3");
        }

        public void InvalidateAdminCounts()
        {
            _cache.Remove(AdminSidebarCountsKey);
        }
    }
}
