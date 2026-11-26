using System.Security.Cryptography;
using System.Text;

namespace DoAnCoSo.Services
{
    /// <summary>
    /// Dịch vụ băm và xác thực mật khẩu an toàn chuẩn PBKDF2-SHA256.
    /// Hỗ trợ tương thích ngược với mật khẩu cũ (plaintext) và tự động nâng cấp lên hash khi đăng nhập.
    /// Độ dài chuỗi hash cố định 83 ký tự (tương thích cột MatKhau NVARCHAR(100)).
    /// </summary>
    public static class PasswordHasherService
    {
        private const string Prefix = "PBKDF2";
        private const int Iterations = 100_000;
        private const int SaltSize = 16;
        private const int HashSize = 32;

        public static bool IsHashed(string? storedPassword)
        {
            return !string.IsNullOrEmpty(storedPassword)
                && storedPassword.StartsWith(Prefix + "$", StringComparison.Ordinal);
        }

        public static string HashPassword(string password)
        {
            if (string.IsNullOrEmpty(password))
            {
                throw new ArgumentException("Mật khẩu không được để trống.", nameof(password));
            }

            byte[] salt = RandomNumberGenerator.GetBytes(SaltSize);
            byte[] hash = Rfc2898DeriveBytes.Pbkdf2(
                Encoding.UTF8.GetBytes(password),
                salt,
                Iterations,
                HashAlgorithmName.SHA256,
                HashSize);

            return $"{Prefix}${Iterations}${Convert.ToBase64String(salt)}${Convert.ToBase64String(hash)}";
        }

        public static bool VerifyPassword(string? inputPassword, string? storedPassword, out bool needsRehash)
        {
            needsRehash = false;
            if (string.IsNullOrEmpty(inputPassword) || string.IsNullOrEmpty(storedPassword))
            {
                return false;
            }

            if (!IsHashed(storedPassword))
            {
                // So sánh an toàn thời gian hằng cho dữ liệu cũ chưa băm, đồng thời đánh dấu cần nâng cấp hash
                byte[] inputBytes = Encoding.UTF8.GetBytes(inputPassword.Trim());
                byte[] storedBytes = Encoding.UTF8.GetBytes(storedPassword.Trim());
                bool legacyMatch = inputBytes.Length == storedBytes.Length
                    && CryptographicOperations.FixedTimeEquals(inputBytes, storedBytes);
                if (legacyMatch)
                {
                    needsRehash = true;
                }
                return legacyMatch;
            }

            var parts = storedPassword.Split('$');
            if (parts.Length != 4 || parts[0] != Prefix || !int.TryParse(parts[1], out int iterations) || iterations < 10_000)
            {
                return false;
            }

            try
            {
                byte[] salt = Convert.FromBase64String(parts[2]);
                byte[] expectedHash = Convert.FromBase64String(parts[3]);
                byte[] actualHash = Rfc2898DeriveBytes.Pbkdf2(
                    Encoding.UTF8.GetBytes(inputPassword),
                    salt,
                    iterations,
                    HashAlgorithmName.SHA256,
                    expectedHash.Length);

                return CryptographicOperations.FixedTimeEquals(actualHash, expectedHash);
            }
            catch (FormatException)
            {
                return false;
            }
        }
    }
}
