namespace DoAnCoSo.Models
{
    public class ProductSalesMetric
    {
        public int MaSanPham { get; set; }
        public int TotalSold { get; set; }
        public decimal Revenue { get; set; }
    }

    public class AdminDashboardViewModel
    {
        public decimal DisplayRevenue { get; set; }
        public decimal AvgOrderValue { get; set; }
        public int TotalOrdersCount { get; set; }
        public int PendingCount { get; set; }

        public decimal CodTotal { get; set; }
        public int CodCount { get; set; }
        public int CodPercent { get; set; }
        public decimal SepayTotal { get; set; }
        public int SepayCount { get; set; }
        public int SepayPercent { get; set; }

        public int TotalProductsCount { get; set; }
        public int TotalVariantsCount { get; set; }
        public int TotalCategoriesCount { get; set; }
        public int TotalStockCount { get; set; }

        public int UniqueCustomersCount { get; set; }
        public int TotalAccountsCount { get; set; }
        public int TotalPointsCount { get; set; }
        public int TotalCollectionsCount { get; set; }
        public int TotalPinsCount { get; set; }

        public List<SanPham> Top5Products { get; set; } = new();
        public Dictionary<int, ProductSalesMetric> SoldByProduct { get; set; } = new();
        public List<DonHang> RecentOrders { get; set; } = new();
    }
}
