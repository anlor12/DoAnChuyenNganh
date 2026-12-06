using System.Net.Http.Headers;
using DoAnCoSo.Data;
using Microsoft.EntityFrameworkCore;

namespace DoAnCoSo.Services
{
    /// <summary>
    /// Dịch vụ lưu trữ và phân giải đường dẫn media (Supabase Storage CDN + fallback thư mục wwwroot cục bộ).
    /// </summary>
    public class MediaStorageService
    {
        private static readonly HashSet<string> AllowedExtensions = new(StringComparer.OrdinalIgnoreCase)
        {
            ".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".glb", ".gltf"
        };

        private static readonly Dictionary<string, string> MimeByExtension = new(StringComparer.OrdinalIgnoreCase)
        {
            [".jpg"] = "image/jpeg",
            [".jpeg"] = "image/jpeg",
            [".png"] = "image/png",
            [".webp"] = "image/webp",
            [".gif"] = "image/gif",
            [".svg"] = "image/svg+xml",
            [".glb"] = "model/gltf-binary",
            [".gltf"] = "model/gltf+json"
        };

        private static readonly HashSet<string> ManagedSubfolders = new(StringComparer.OrdinalIgnoreCase)
        {
            "products", "variants", "categories", "lookbooks", "news", "gifts", "about", "reviews", "models3d", "fabrics"
        };

        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly IWebHostEnvironment _env;
        private readonly IServiceScopeFactory _scopeFactory;

        public MediaStorageService(
            HttpClient httpClient,
            IConfiguration configuration,
            IWebHostEnvironment env,
            IServiceScopeFactory scopeFactory)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _env = env;
            _scopeFactory = scopeFactory;
        }

        public string SupabaseUrl => (_configuration["Supabase:Url"] ?? string.Empty).Trim().TrimEnd('/');
        public string Bucket => (_configuration["Supabase:Bucket"] ?? "annguyen").Trim().Trim('/');

        public string PublicBaseUrl
        {
            get
            {
                var configured = (_configuration["Supabase:PublicBaseUrl"] ?? string.Empty).Trim().TrimEnd('/');
                if (!string.IsNullOrEmpty(configured)) return configured;
                if (!string.IsNullOrEmpty(SupabaseUrl) && !string.IsNullOrEmpty(Bucket))
                    return $"{SupabaseUrl}/storage/v1/object/public/{Bucket}";
                return string.Empty;
            }
        }

        public string ResolveUrl(string? path)
        {
            if (string.IsNullOrWhiteSpace(path))
            {
                return string.IsNullOrEmpty(PublicBaseUrl) ? "/images/no-image.png" : $"{PublicBaseUrl}/images/no-image.png";
            }

            if (path.StartsWith("http://", StringComparison.OrdinalIgnoreCase)
                || path.StartsWith("https://", StringComparison.OrdinalIgnoreCase)
                || path.StartsWith("data:", StringComparison.OrdinalIgnoreCase))
            {
                return path;
            }

            if (!string.IsNullOrEmpty(PublicBaseUrl)
                && (path.StartsWith("/images/", StringComparison.OrdinalIgnoreCase)
                    || path.StartsWith("/videos/", StringComparison.OrdinalIgnoreCase)))
            {
                return $"{PublicBaseUrl}{path}";
            }

            return path;
        }

        private async Task<string> GetServiceKeyAsync()
        {
            var key = (_configuration["Supabase:ServiceKey"] ?? Environment.GetEnvironmentVariable("SUPABASE_SERVICE_KEY") ?? string.Empty).Trim();
            if (!string.IsNullOrEmpty(key)) return key;

            using var scope = _scopeFactory.CreateScope();
            var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
            var cfg = await db.CauHinhHeThongs.AsNoTracking().FirstOrDefaultAsync(c => c.Key == "Supabase_ServiceKey");
            return cfg?.Value?.Trim() ?? string.Empty;
        }

        public async Task<string?> SaveImageAsync(IFormFile? imageFile, string subfolder, string? filePrefix = null)
        {
            if (imageFile == null || imageFile.Length == 0)
                return null;

            var extension = Path.GetExtension(imageFile.FileName).ToLowerInvariant();
            if (!AllowedExtensions.Contains(extension))
                return null;

            var cleanSubfolder = subfolder.Trim('/');
            var prefix = string.IsNullOrEmpty(filePrefix) ? string.Empty : filePrefix;
            var uniqueFileName = $"{prefix}{Guid.NewGuid()}{extension}";
            var relativeObjectPath = $"images/{cleanSubfolder}/{uniqueFileName}";

            var serviceKey = await GetServiceKeyAsync();
            if (!string.IsNullOrEmpty(SupabaseUrl) && !string.IsNullOrEmpty(serviceKey))
            {
                await using var ms = new MemoryStream();
                await imageFile.CopyToAsync(ms);
                var bytes = ms.ToArray();

                var uploadUrl = $"{SupabaseUrl}/storage/v1/object/{Bucket}/{relativeObjectPath}";
                using var req = new HttpRequestMessage(HttpMethod.Post, uploadUrl);
                req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", serviceKey);
                req.Headers.Add("apikey", serviceKey);
                req.Headers.Add("x-upsert", "true");
                req.Headers.Add("cache-control", "31536000");
                req.Content = new ByteArrayContent(bytes);
                req.Content.Headers.ContentType = new MediaTypeHeaderValue(MimeByExtension.GetValueOrDefault(extension, "application/octet-stream"));

                var resp = await _httpClient.SendAsync(req);
                if (resp.IsSuccessStatusCode)
                {
                    return $"{PublicBaseUrl}/{relativeObjectPath}";
                }
            }

            // Fallback về lưu cục bộ nếu chưa cấu hình Supabase ServiceKey
            var webRoot = string.IsNullOrEmpty(_env.WebRootPath)
                ? Path.Combine(Directory.GetCurrentDirectory(), "wwwroot")
                : _env.WebRootPath;
            var uploadsFolder = Path.Combine(webRoot, "images", cleanSubfolder);
            Directory.CreateDirectory(uploadsFolder);

            var filePath = Path.Combine(uploadsFolder, uniqueFileName);
            using (var fileStream = new FileStream(filePath, FileMode.Create))
            {
                await imageFile.CopyToAsync(fileStream);
            }

            return $"/{relativeObjectPath}";
        }

        public const long MaxModel3DSizeBytes = 15L * 1024 * 1024;

        public (bool IsValid, string? ErrorMessage) ValidateModel3DFile(IFormFile? modelFile)
        {
            if (modelFile == null || modelFile.Length == 0)
                return (true, null);

            var extension = Path.GetExtension(modelFile.FileName).ToLowerInvariant();
            if (extension != ".glb" && extension != ".gltf")
                return (false, "Chỉ hỗ trợ định dạng tệp 3D .glb hoặc .gltf.");

            if (modelFile.Length > MaxModel3DSizeBytes)
                return (false, "Dung lượng tệp 3D tối đa là 15 MB.");

            try
            {
                using var stream = modelFile.OpenReadStream();
                Span<byte> header = stackalloc byte[4];
                int bytesRead = stream.Read(header);
                if (extension == ".glb")
                {
                    // Magic header nhị phân chuẩn GLB là 4 byte ASCII "glTF" (0x67, 0x6C, 0x54, 0x46)
                    if (bytesRead < 4 || header[0] != 0x67 || header[1] != 0x6C || header[2] != 0x54 || header[3] != 0x46)
                        return (false, "Tệp .GLB không hợp lệ (thiếu magic header 'glTF'). Vui lòng kiểm tra lại.");
                }
                else
                {
                    // .gltf JSON bắt đầu bằng '{' (bỏ qua khoảng trắng/BOM)
                    stream.Position = 0;
                    using var sr = new StreamReader(stream);
                    int ch;
                    char firstChar = '\0';
                    while ((ch = sr.Read()) != -1)
                    {
                        if (!char.IsWhiteSpace((char)ch)) { firstChar = (char)ch; break; }
                    }
                    if (firstChar != '{')
                        return (false, "Tệp .GLTF không phải định dạng JSON hợp lệ.");
                }
            }
            catch
            {
                return (false, "Không thể đọc nội dung tệp 3D để kiểm tra định dạng.");
            }

            return (true, null);
        }

        public async Task<string?> SaveModel3DAsync(IFormFile? modelFile)
        {
            var (isValid, _) = ValidateModel3DFile(modelFile);
            if (!isValid || modelFile == null || modelFile.Length == 0)
                return null;

            var extension = Path.GetExtension(modelFile.FileName).ToLowerInvariant();
            var fileName = $"custom_{Guid.NewGuid()}{extension}";
            var relativeObjectPath = $"models3d/{fileName}";

            var serviceKey = await GetServiceKeyAsync();
            if (!string.IsNullOrEmpty(SupabaseUrl) && !string.IsNullOrEmpty(serviceKey))
            {
                try
                {
                    await using var ms = new MemoryStream();
                    await modelFile.CopyToAsync(ms);
                    var bytes = ms.ToArray();

                    var uploadUrl = $"{SupabaseUrl}/storage/v1/object/{Bucket}/{relativeObjectPath}";
                    using var req = new HttpRequestMessage(HttpMethod.Post, uploadUrl);
                    req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", serviceKey);
                    req.Headers.Add("apikey", serviceKey);
                    req.Headers.Add("x-upsert", "true");
                    req.Headers.Add("cache-control", "31536000");
                    req.Content = new ByteArrayContent(bytes);
                    req.Content.Headers.ContentType = new MediaTypeHeaderValue(MimeByExtension.GetValueOrDefault(extension, "application/octet-stream"));

                    var resp = await _httpClient.SendAsync(req);
                    if (resp.IsSuccessStatusCode)
                    {
                        return $"{PublicBaseUrl}/{relativeObjectPath}";
                    }
                }
                catch
                {
                    // Tự động fallback về lưu thư mục cục bộ nếu upload cloud lỗi
                }
            }

            var webRoot = string.IsNullOrEmpty(_env.WebRootPath)
                ? Path.Combine(Directory.GetCurrentDirectory(), "wwwroot")
                : _env.WebRootPath;
            var folder = Path.Combine(webRoot, "uploads", "3d", "models");
            Directory.CreateDirectory(folder);

            var fullPath = Path.Combine(folder, fileName);
            using (var stream = new FileStream(fullPath, FileMode.Create))
            {
                await modelFile.CopyToAsync(stream);
            }

            return $"/uploads/3d/models/{fileName}";
        }

        public void DeleteLocalModel3D(string? modelPath)
        {
            if (string.IsNullOrWhiteSpace(modelPath)) return;
            var trimmed = modelPath.Trim();
            if (!trimmed.StartsWith("/uploads/3d/models/", StringComparison.OrdinalIgnoreCase)
                && !trimmed.StartsWith("/models/custom/", StringComparison.OrdinalIgnoreCase))
                return;

            var webRoot = string.IsNullOrEmpty(_env.WebRootPath)
                ? Path.Combine(Directory.GetCurrentDirectory(), "wwwroot")
                : _env.WebRootPath;
            var rel = trimmed.TrimStart('/').Replace('/', Path.DirectorySeparatorChar);
            var fullPath = Path.Combine(webRoot, rel);
            if (File.Exists(fullPath))
            {
                try { File.Delete(fullPath); } catch { }
            }
        }

        public async Task DeleteImageAsync(string? imagePath)
        {
            if (string.IsNullOrWhiteSpace(imagePath))
                return;

            var trimmed = imagePath.Trim();

            // 1. Xóa trên Supabase Storage nếu là URL thuộc bucket hiện tại và nằm trong thư mục upload được quản lý
            if (!string.IsNullOrEmpty(PublicBaseUrl) && trimmed.StartsWith(PublicBaseUrl + "/images/", StringComparison.OrdinalIgnoreCase))
            {
                var relPath = trimmed[(PublicBaseUrl.Length + 1)..]; // "images/products/xxx.jpg"
                var parts = relPath.Split('/', StringSplitOptions.RemoveEmptyEntries);
                if (parts.Length >= 3 && ManagedSubfolders.Contains(parts[1]))
                {
                    var serviceKey = await GetServiceKeyAsync();
                    if (!string.IsNullOrEmpty(SupabaseUrl) && !string.IsNullOrEmpty(serviceKey))
                    {
                        var deleteUrl = $"{SupabaseUrl}/storage/v1/object/{Bucket}/{relPath}";
                        using var req = new HttpRequestMessage(HttpMethod.Delete, deleteUrl);
                        req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", serviceKey);
                        req.Headers.Add("apikey", serviceKey);
                        try
                        {
                            await _httpClient.SendAsync(req);
                        }
                        catch
                        {
                            // Bỏ qua lỗi mạng khi dọn file cũ
                        }
                    }
                }
                return;
            }

            // 2. Xóa file cục bộ nếu còn tồn tại trên đĩa
            var normalized = trimmed.Replace('\\', '/');
            if (!normalized.StartsWith("/images/", StringComparison.OrdinalIgnoreCase))
                return;

            var segs = normalized.TrimStart('/').Split('/', StringSplitOptions.RemoveEmptyEntries);
            if (segs.Length < 3 || !ManagedSubfolders.Contains(segs[1]))
                return;

            var webRoot = string.IsNullOrEmpty(_env.WebRootPath)
                ? Path.Combine(Directory.GetCurrentDirectory(), "wwwroot")
                : _env.WebRootPath;
            var fullPath = Path.Combine(webRoot, normalized.TrimStart('/').Replace("/", Path.DirectorySeparatorChar.ToString()));
            if (File.Exists(fullPath))
            {
                File.Delete(fullPath);
            }
        }
    }
}
