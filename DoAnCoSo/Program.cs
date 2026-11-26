using DoAnCoSo.Data;
using Microsoft.AspNetCore.DataProtection;
using Microsoft.AspNetCore.HttpOverrides;
using Microsoft.AspNetCore.ResponseCompression;
using Microsoft.EntityFrameworkCore;

// ==========================================
// KHỞI TẠO BỘ DỰNG ỨNG DỤNG (WEBAPPLICATIONBUILDER)
// ==========================================
var builder = WebApplication.CreateBuilder(args);

// Ẩn header Server của Kestrel để giảm lộ thông tin hạ tầng trên môi trường Web Public
builder.WebHost.ConfigureKestrel(options =>
{
    options.AddServerHeader = false;
});

// 1. Đăng ký dịch vụ MVC (Model-View-Controller)
builder.Services.AddControllersWithViews();

// 2. Cấu hình và kết nối cơ sở dữ liệu SQL Server thông qua Entity Framework Core (EF Core)
var defaultConn = builder.Configuration.GetConnectionString("DefaultConnection") ?? string.Empty;
if (!string.IsNullOrWhiteSpace(defaultConn) && !defaultConn.Contains("TrustServerCertificate", StringComparison.OrdinalIgnoreCase))
{
    defaultConn = defaultConn.TrimEnd(';') + ";TrustServerCertificate=True;";
}
builder.Services.AddDbContext<ApplicationDbContext>(options =>
    options.UseSqlServer(defaultConn));

// 3. Cấu hình Forwarded Headers cho Reverse Proxy (Nginx, Cloudflare, IIS, Docker, Railway/Render/Azure)
builder.Services.Configure<ForwardedHeadersOptions>(options =>
{
    options.ForwardedHeaders = ForwardedHeaders.XForwardedFor
                             | ForwardedHeaders.XForwardedProto
                             | ForwardedHeaders.XForwardedHost;
    options.KnownNetworks.Clear();
    options.KnownProxies.Clear();
});

// 4. Cấu hình HSTS (HTTP Strict Transport Security) chuẩn Production HTTPS (1 năm + IncludeSubDomains + Preload)
builder.Services.AddHsts(options =>
{
    options.Preload = true;
    options.IncludeSubDomains = true;
    options.MaxAge = TimeSpan.FromDays(365);
});

// 5. Cấu hình DataProtection lưu key bền vững để Cookie Session & AntiForgery không bị mất khi restart/deploy
var dataProtectionKeysPath = builder.Configuration["DataProtection:KeysPath"]
    ?? Path.Combine(builder.Environment.ContentRootPath, "App_Data", "DataProtection-Keys");
var dpBuilder = builder.Services.AddDataProtection()
    .SetApplicationName("FashionStore");
try
{
    Directory.CreateDirectory(dataProtectionKeysPath);
    dpBuilder.PersistKeysToFileSystem(new DirectoryInfo(dataProtectionKeysPath));
}
catch
{
    // Nếu môi trường shared hosting không cho ghi thư mục App_Data, dùng cấu hình DataProtection mặc định của máy chủ
}

// 6. Cấu hình nén phản hồi Brotli & Gzip qua HTTPS để tối ưu tốc độ tải trang
builder.Services.AddResponseCompression(options =>
{
    options.EnableForHttps = true;
    options.Providers.Add<BrotliCompressionProvider>();
    options.Providers.Add<GzipCompressionProvider>();
});

// 7. Cấu hình Session & AntiForgery Cookie bảo mật chuẩn HTTPS
builder.Services.AddSession(options =>
{
    options.IdleTimeout = TimeSpan.FromMinutes(30);
    options.Cookie.Name = ".FashionStore.Session";
    options.Cookie.HttpOnly = true;
    options.Cookie.IsEssential = true;
    options.Cookie.SameSite = SameSiteMode.Lax;
    options.Cookie.SecurePolicy = CookieSecurePolicy.SameAsRequest;
});

builder.Services.AddAntiforgery(options =>
{
    options.Cookie.Name = ".FashionStore.Antiforgery";
    options.Cookie.HttpOnly = true;
    options.Cookie.SameSite = SameSiteMode.Lax;
    options.Cookie.SecurePolicy = CookieSecurePolicy.SameAsRequest;
});

// 8. Đăng ký HttpContextAccessor, HttpClient và các Dịch vụ nghiệp vụ
builder.Services.AddHttpContextAccessor();
builder.Services.AddHttpClient();

builder.Services.AddHttpClient<DoAnCoSo.Services.GeminiService>(client =>
{
    client.Timeout = TimeSpan.FromMinutes(5);
});

builder.Services.AddHttpClient<DoAnCoSo.Services.VtonService>(client =>
{
    client.Timeout = TimeSpan.FromMinutes(2);
});

builder.Services.AddScoped<DoAnCoSo.Services.AbandonedCartService>();
builder.Services.AddScoped<DoAnCoSo.Services.LoyaltyService>();
builder.Services.AddScoped<DoAnCoSo.Services.AuditLogService>();

// ==========================================
// XÂY DỰNG ỨNG DỤNG (BUILD WEB APPLICATION)
// ==========================================
var app = builder.Build();

// ==========================================
// CẤU HÌNH MIDDLEWARE PIPELINE (LUỒNG XỬ LÝ REQUEST)
// ==========================================

// Luôn xử lý Forwarded Headers đầu tiên để Request.Scheme (https) và RemoteIpAddress chính xác sau Reverse Proxy
app.UseForwardedHeaders();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Home/Error");
    app.UseHsts();
}

app.UseWhen(
    context => !context.Request.Path.StartsWithSegments("/health") && !context.Request.Path.StartsWithSegments("/api"),
    subApp => subApp.UseStatusCodePagesWithReExecute("/Home/HttpStatus", "?code={0}"));

// Bổ sung các HTTP Security Headers tiêu chuẩn cho Web HTTPS
app.Use(async (context, next) =>
{
    var headers = context.Response.Headers;
    headers.TryAdd("X-Content-Type-Options", "nosniff");
    headers.TryAdd("X-Frame-Options", "SAMEORIGIN");
    headers.TryAdd("Referrer-Policy", "strict-origin-when-cross-origin");
    headers.TryAdd("X-Permitted-Cross-Domain-Policies", "none");
    // Cho phép camera=(self) để tính năng Thử đồ ảo (Virtual Try-On) hoạt động trên HTTPS
    headers.TryAdd("Permissions-Policy", "camera=(self), microphone=(), geolocation=(), payment=()");

    if (context.Request.IsHttps)
    {
        // Tự động nâng cấp mọi tài nguyên http:// sang https:// để tránh lỗi Mixed Content
        headers.TryAdd("Content-Security-Policy", "upgrade-insecure-requests;");
    }

    await next();
});

// Chuyển hướng HTTP sang HTTPS (bỏ qua endpoint /health nội bộ cho Load Balancer / Docker probe)
var enableHttpsRedirect = app.Configuration.GetValue("HttpsRedirection:Enabled", true);
if (enableHttpsRedirect)
{
    app.UseWhen(
        context => !context.Request.Path.StartsWithSegments("/health"),
        subApp => subApp.UseHttpsRedirection());
}

app.UseResponseCompression();

// Phục vụ file tĩnh từ wwwroot với Cache-Control tối ưu ở môi trường Production
app.UseStaticFiles(new StaticFileOptions
{
    OnPrepareResponse = ctx =>
    {
        if (!app.Environment.IsDevelopment())
        {
            ctx.Context.Response.Headers.TryAdd("Cache-Control", "public,max-age=604800");
        }
    }
});

app.UseRouting();

app.UseSession();

app.UseAuthorization();

// Health Check Endpoints cho Load Balancer / Reverse Proxy / Uptime Monitor
app.MapGet("/health/live", () => Results.Ok(new { status = "Live", timestamp = DateTime.UtcNow }));
app.MapGet("/health", async (ApplicationDbContext db) =>
{
    try
    {
        var canConnect = await db.Database.CanConnectAsync();
        return canConnect
            ? Results.Ok(new { status = "Healthy", database = "Connected", timestamp = DateTime.UtcNow })
            : Results.StatusCode(StatusCodes.Status503ServiceUnavailable);
    }
    catch
    {
        return Results.StatusCode(StatusCodes.Status503ServiceUnavailable);
    }
});

app.MapControllerRoute(
    name: "default",
    pattern: "{controller=Home}/{action=Index}/{id?}");

// Khởi tạo dữ liệu mặc định (Database Initialization & Seeding)
using (var scope = app.Services.CreateScope())
{
    var services = scope.ServiceProvider;
    try
    {
        var context = services.GetRequiredService<ApplicationDbContext>();
        DbInitializer.Initialize(context);
    }
    catch (Exception ex)
    {
        var logger = services.GetRequiredService<ILogger<Program>>();
        logger.LogError(ex, "Có lỗi xảy ra khi seed dữ liệu danh mục sản phẩm.");
    }
}

app.Run();
