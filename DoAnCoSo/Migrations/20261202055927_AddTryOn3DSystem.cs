using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace DoAnCoSo.Migrations
{
    /// <inheritdoc />
    public partial class AddTryOn3DSystem : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "OAuthId",
                table: "TaiKhoans",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "OAuthProvider",
                table: "TaiKhoans",
                type: "nvarchar(50)",
                maxLength: 50,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "ChatLieuVai3D",
                table: "SanPhams",
                type: "nvarchar(30)",
                maxLength: 30,
                nullable: true);

            migrationBuilder.AddColumn<bool>(
                name: "ChoPhepThu3D",
                table: "SanPhams",
                type: "bit",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<string>(
                name: "CustomGlbUrl",
                table: "SanPhams",
                type: "nvarchar(500)",
                maxLength: 500,
                nullable: true);

            migrationBuilder.AddColumn<decimal>(
                name: "DoCoGianVai",
                table: "SanPhams",
                type: "decimal(18,2)",
                precision: 18,
                scale: 2,
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<string>(
                name: "FormDang3D",
                table: "SanPhams",
                type: "nvarchar(20)",
                maxLength: 20,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "HinhAnh2",
                table: "SanPhams",
                type: "nvarchar(255)",
                maxLength: 255,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "HinhAnh3",
                table: "SanPhams",
                type: "nvarchar(255)",
                maxLength: 255,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "HinhAnh4",
                table: "SanPhams",
                type: "nvarchar(255)",
                maxLength: 255,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "MaPhoi3D",
                table: "SanPhams",
                type: "nvarchar(50)",
                maxLength: 50,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "ViTriMac3D",
                table: "SanPhams",
                type: "nvarchar(30)",
                maxLength: 30,
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "DiemTichLuy",
                table: "NguoiDungs",
                type: "int",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<string>(
                name: "HangVip",
                table: "NguoiDungs",
                type: "nvarchar(50)",
                maxLength: 50,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "MaGioiThieu",
                table: "NguoiDungs",
                type: "nvarchar(50)",
                maxLength: 50,
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "NguoiGioiThieuId",
                table: "NguoiDungs",
                type: "int",
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "SoNguoiDaGioiThieu",
                table: "NguoiDungs",
                type: "int",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<decimal>(
                name: "TongChiTieu",
                table: "NguoiDungs",
                type: "decimal(18,2)",
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<int>(
                name: "MaLoaiCha",
                table: "LoaiSanPhams",
                type: "int",
                nullable: true);

            migrationBuilder.AddColumn<bool>(
                name: "ChiDanhChoKhachMoi",
                table: "KhuyenMais",
                type: "bit",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<decimal>(
                name: "GiaTriDonToiThieu",
                table: "KhuyenMais",
                type: "decimal(18,2)",
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<decimal>(
                name: "GiamToiDa",
                table: "KhuyenMais",
                type: "decimal(18,2)",
                nullable: true);

            migrationBuilder.AddColumn<bool>(
                name: "HienThiTrangChu",
                table: "KhuyenMais",
                type: "bit",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<string>(
                name: "HinhAnhQuaTang",
                table: "KhuyenMais",
                type: "nvarchar(500)",
                maxLength: 500,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "LoaiKhuyenMai",
                table: "KhuyenMais",
                type: "nvarchar(50)",
                maxLength: 50,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<int>(
                name: "MaLoaiSanPhamApDung",
                table: "KhuyenMais",
                type: "int",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "MoTa",
                table: "KhuyenMais",
                type: "nvarchar(500)",
                maxLength: 500,
                nullable: true);

            migrationBuilder.AddColumn<DateTime>(
                name: "NgayBatDau",
                table: "KhuyenMais",
                type: "datetime2",
                nullable: false,
                defaultValue: new DateTime(1, 1, 1, 0, 0, 0, 0, DateTimeKind.Unspecified));

            migrationBuilder.AddColumn<string>(
                name: "QuaTangKem",
                table: "KhuyenMais",
                type: "nvarchar(200)",
                maxLength: 200,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "TenChuongTrinh",
                table: "KhuyenMais",
                type: "nvarchar(150)",
                maxLength: 150,
                nullable: true);

            migrationBuilder.AlterColumn<int>(
                name: "MaNguoiDung",
                table: "GoiYKichCos",
                type: "int",
                nullable: true,
                oldClrType: typeof(int),
                oldType: "int");

            migrationBuilder.AlterColumn<int>(
                name: "MaBienThe",
                table: "GoiYKichCos",
                type: "int",
                nullable: true,
                oldClrType: typeof(int),
                oldType: "int");

            migrationBuilder.AddColumn<decimal>(
                name: "ChieuDaiTrangPhucCm",
                table: "GoiYKichCos",
                type: "decimal(18,2)",
                precision: 18,
                scale: 2,
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "MaSanPham",
                table: "GoiYKichCos",
                type: "int",
                nullable: true);

            migrationBuilder.AddColumn<decimal>(
                name: "RongVaiTrangPhucCm",
                table: "GoiYKichCos",
                type: "decimal(18,2)",
                precision: 18,
                scale: 2,
                nullable: true);

            migrationBuilder.AddColumn<decimal>(
                name: "VongEoTrangPhucCm",
                table: "GoiYKichCos",
                type: "decimal(18,2)",
                precision: 18,
                scale: 2,
                nullable: true);

            migrationBuilder.AddColumn<decimal>(
                name: "VongHongTrangPhucCm",
                table: "GoiYKichCos",
                type: "decimal(18,2)",
                precision: 18,
                scale: 2,
                nullable: true);

            migrationBuilder.AddColumn<decimal>(
                name: "VongNgucTrangPhucCm",
                table: "GoiYKichCos",
                type: "decimal(18,2)",
                precision: 18,
                scale: 2,
                nullable: true);

            migrationBuilder.AddColumn<bool>(
                name: "DaGuiNhacNho",
                table: "GioHangs",
                type: "bit",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<string>(
                name: "MaVoucherCuuGio",
                table: "GioHangs",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<DateTime>(
                name: "NgayCapNhat",
                table: "GioHangs",
                type: "datetime2",
                nullable: false,
                defaultValue: new DateTime(1, 1, 1, 0, 0, 0, 0, DateTimeKind.Unspecified));

            migrationBuilder.AddColumn<DateTime>(
                name: "NgayGuiNhacNho",
                table: "GioHangs",
                type: "datetime2",
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "SoLanNhacNho",
                table: "GioHangs",
                type: "int",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<int>(
                name: "ChietKhauVip",
                table: "DonHangs",
                type: "int",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<int>(
                name: "DiemSuDung",
                table: "DonHangs",
                type: "int",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<string>(
                name: "DonViVanChuyen",
                table: "DonHangs",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "LichSuVanChuyen",
                table: "DonHangs",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "MaGiaoDichThanhToan",
                table: "DonHangs",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "MaVanDon",
                table: "DonHangs",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "NhanVienGiaoHang",
                table: "DonHangs",
                type: "nvarchar(150)",
                maxLength: 150,
                nullable: true);

            migrationBuilder.AddColumn<decimal>(
                name: "PhiGiaoHang",
                table: "DonHangs",
                type: "decimal(18,2)",
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<string>(
                name: "PhuongXa",
                table: "DonHangs",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "QuaTangKem",
                table: "DonHangs",
                type: "nvarchar(200)",
                maxLength: 200,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "QuanHuyen",
                table: "DonHangs",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AddColumn<decimal>(
                name: "SoTienGiamDiem",
                table: "DonHangs",
                type: "decimal(18,2)",
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<decimal>(
                name: "SoTienGiamVip",
                table: "DonHangs",
                type: "decimal(18,2)",
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<string>(
                name: "TinhThanh",
                table: "DonHangs",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AddColumn<double>(
                name: "CanNang",
                table: "DanhGias",
                type: "float",
                nullable: true);

            migrationBuilder.AddColumn<double>(
                name: "ChieuCao",
                table: "DanhGias",
                type: "float",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "DoVuaVan",
                table: "DanhGias",
                type: "nvarchar(50)",
                maxLength: 50,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "HinhAnh",
                table: "DanhGias",
                type: "nvarchar(500)",
                maxLength: 500,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "SizeDaMua",
                table: "DanhGias",
                type: "nvarchar(20)",
                maxLength: 20,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "AnhTextureVaiUrl",
                table: "BienTheSanPhams",
                type: "nvarchar(500)",
                maxLength: 500,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "MaMauHex",
                table: "BienTheSanPhams",
                type: "nvarchar(15)",
                maxLength: 15,
                nullable: true);

            migrationBuilder.CreateTable(
                name: "BaiViets",
                columns: table => new
                {
                    MaBaiViet = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    TieuDe = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: false),
                    Slug = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: true),
                    TomTat = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    NoiDung = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    HinhAnh = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    TacGia = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    ChuyenMuc = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    LuotXem = table.Column<int>(type: "int", nullable: false),
                    NoiBat = table.Column<bool>(type: "bit", nullable: false),
                    TrangThai = table.Column<bool>(type: "bit", nullable: false),
                    NgayTao = table.Column<DateTime>(type: "datetime2", nullable: false),
                    NgayCapNhat = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_BaiViets", x => x.MaBaiViet);
                });

            migrationBuilder.CreateTable(
                name: "HoSoVocDangs",
                columns: table => new
                {
                    MaHoSo = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    MaNguoiDung = table.Column<int>(type: "int", nullable: true),
                    SessionKey = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    GioiTinh = table.Column<string>(type: "nvarchar(15)", maxLength: 15, nullable: false),
                    ChieuCaoCm = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false),
                    CanNangKg = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false),
                    RongVaiCm = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false),
                    VongNgucCm = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false),
                    VongEoCm = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false),
                    VongHongCm = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false),
                    MaMauDaHex = table.Column<string>(type: "nvarchar(15)", maxLength: 15, nullable: false),
                    MorphTargetsJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    NguonDuLieu = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    NgayCapNhat = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_HoSoVocDangs", x => x.MaHoSo);
                    table.ForeignKey(
                        name: "FK_HoSoVocDangs_NguoiDungs_MaNguoiDung",
                        column: x => x.MaNguoiDung,
                        principalTable: "NguoiDungs",
                        principalColumn: "MaNguoiDung",
                        onDelete: ReferentialAction.SetNull);
                });

            migrationBuilder.CreateTable(
                name: "LichSuDiemThuongs",
                columns: table => new
                {
                    Id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    MaNguoiDung = table.Column<int>(type: "int", nullable: false),
                    SoDiem = table.Column<int>(type: "int", nullable: false),
                    LoaiGiaoDich = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    MoTa = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: false),
                    MaDonHang = table.Column<int>(type: "int", nullable: true),
                    NgayGiaoDich = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LichSuDiemThuongs", x => x.Id);
                    table.ForeignKey(
                        name: "FK_LichSuDiemThuongs_DonHangs_MaDonHang",
                        column: x => x.MaDonHang,
                        principalTable: "DonHangs",
                        principalColumn: "MaDonHang");
                    table.ForeignKey(
                        name: "FK_LichSuDiemThuongs_NguoiDungs_MaNguoiDung",
                        column: x => x.MaNguoiDung,
                        principalTable: "NguoiDungs",
                        principalColumn: "MaNguoiDung",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "NhatKyHeThongs",
                columns: table => new
                {
                    Id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    TenDangNhap = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    HoTen = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    VaiTro = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    HanhDong = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    MoTa = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: false),
                    DoiTuongAnhHuong = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    GiaTriCu = table.Column<string>(type: "nvarchar(1000)", maxLength: 1000, nullable: true),
                    GiaTriMoi = table.Column<string>(type: "nvarchar(1000)", maxLength: 1000, nullable: true),
                    DiaChiIp = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    UserAgent = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: true),
                    MucDo = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    ThoiGian = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_NhatKyHeThongs", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ThongBaoHetHangs",
                columns: table => new
                {
                    MaThongBao = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    MaSanPham = table.Column<int>(type: "int", nullable: false),
                    MaBienThe = table.Column<int>(type: "int", nullable: true),
                    LienHe = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    Size = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: true),
                    MauSac = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    NgayDangKy = table.Column<DateTime>(type: "datetime2", nullable: false),
                    DaThongBao = table.Column<bool>(type: "bit", nullable: false),
                    NgayThongBao = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ThongBaoHetHangs", x => x.MaThongBao);
                    table.ForeignKey(
                        name: "FK_ThongBaoHetHangs_BienTheSanPhams_MaBienThe",
                        column: x => x.MaBienThe,
                        principalTable: "BienTheSanPhams",
                        principalColumn: "MaBienThe");
                    table.ForeignKey(
                        name: "FK_ThongBaoHetHangs_SanPhams_MaSanPham",
                        column: x => x.MaSanPham,
                        principalTable: "SanPhams",
                        principalColumn: "MaSanPham",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_LoaiSanPhams_MaLoaiCha",
                table: "LoaiSanPhams",
                column: "MaLoaiCha");

            migrationBuilder.CreateIndex(
                name: "IX_KhuyenMais_MaLoaiSanPhamApDung",
                table: "KhuyenMais",
                column: "MaLoaiSanPhamApDung");

            migrationBuilder.CreateIndex(
                name: "IX_GoiYKichCos_MaSanPham",
                table: "GoiYKichCos",
                column: "MaSanPham");

            migrationBuilder.CreateIndex(
                name: "IX_HoSoVocDangs_MaNguoiDung",
                table: "HoSoVocDangs",
                column: "MaNguoiDung");

            migrationBuilder.CreateIndex(
                name: "IX_HoSoVocDangs_SessionKey",
                table: "HoSoVocDangs",
                column: "SessionKey");

            migrationBuilder.CreateIndex(
                name: "IX_LichSuDiemThuongs_MaDonHang",
                table: "LichSuDiemThuongs",
                column: "MaDonHang");

            migrationBuilder.CreateIndex(
                name: "IX_LichSuDiemThuongs_MaNguoiDung",
                table: "LichSuDiemThuongs",
                column: "MaNguoiDung");

            migrationBuilder.CreateIndex(
                name: "IX_ThongBaoHetHangs_MaBienThe",
                table: "ThongBaoHetHangs",
                column: "MaBienThe");

            migrationBuilder.CreateIndex(
                name: "IX_ThongBaoHetHangs_MaSanPham",
                table: "ThongBaoHetHangs",
                column: "MaSanPham");

            migrationBuilder.AddForeignKey(
                name: "FK_GoiYKichCos_SanPhams_MaSanPham",
                table: "GoiYKichCos",
                column: "MaSanPham",
                principalTable: "SanPhams",
                principalColumn: "MaSanPham");

            migrationBuilder.AddForeignKey(
                name: "FK_KhuyenMais_LoaiSanPhams_MaLoaiSanPhamApDung",
                table: "KhuyenMais",
                column: "MaLoaiSanPhamApDung",
                principalTable: "LoaiSanPhams",
                principalColumn: "MaLoaiSanPham");

            migrationBuilder.AddForeignKey(
                name: "FK_LoaiSanPhams_LoaiSanPhams_MaLoaiCha",
                table: "LoaiSanPhams",
                column: "MaLoaiCha",
                principalTable: "LoaiSanPhams",
                principalColumn: "MaLoaiSanPham",
                onDelete: ReferentialAction.Restrict);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_GoiYKichCos_SanPhams_MaSanPham",
                table: "GoiYKichCos");

            migrationBuilder.DropForeignKey(
                name: "FK_KhuyenMais_LoaiSanPhams_MaLoaiSanPhamApDung",
                table: "KhuyenMais");

            migrationBuilder.DropForeignKey(
                name: "FK_LoaiSanPhams_LoaiSanPhams_MaLoaiCha",
                table: "LoaiSanPhams");

            migrationBuilder.DropTable(
                name: "BaiViets");

            migrationBuilder.DropTable(
                name: "HoSoVocDangs");

            migrationBuilder.DropTable(
                name: "LichSuDiemThuongs");

            migrationBuilder.DropTable(
                name: "NhatKyHeThongs");

            migrationBuilder.DropTable(
                name: "ThongBaoHetHangs");

            migrationBuilder.DropIndex(
                name: "IX_LoaiSanPhams_MaLoaiCha",
                table: "LoaiSanPhams");

            migrationBuilder.DropIndex(
                name: "IX_KhuyenMais_MaLoaiSanPhamApDung",
                table: "KhuyenMais");

            migrationBuilder.DropIndex(
                name: "IX_GoiYKichCos_MaSanPham",
                table: "GoiYKichCos");

            migrationBuilder.DropColumn(
                name: "OAuthId",
                table: "TaiKhoans");

            migrationBuilder.DropColumn(
                name: "OAuthProvider",
                table: "TaiKhoans");

            migrationBuilder.DropColumn(
                name: "ChatLieuVai3D",
                table: "SanPhams");

            migrationBuilder.DropColumn(
                name: "ChoPhepThu3D",
                table: "SanPhams");

            migrationBuilder.DropColumn(
                name: "CustomGlbUrl",
                table: "SanPhams");

            migrationBuilder.DropColumn(
                name: "DoCoGianVai",
                table: "SanPhams");

            migrationBuilder.DropColumn(
                name: "FormDang3D",
                table: "SanPhams");

            migrationBuilder.DropColumn(
                name: "HinhAnh2",
                table: "SanPhams");

            migrationBuilder.DropColumn(
                name: "HinhAnh3",
                table: "SanPhams");

            migrationBuilder.DropColumn(
                name: "HinhAnh4",
                table: "SanPhams");

            migrationBuilder.DropColumn(
                name: "MaPhoi3D",
                table: "SanPhams");

            migrationBuilder.DropColumn(
                name: "ViTriMac3D",
                table: "SanPhams");

            migrationBuilder.DropColumn(
                name: "DiemTichLuy",
                table: "NguoiDungs");

            migrationBuilder.DropColumn(
                name: "HangVip",
                table: "NguoiDungs");

            migrationBuilder.DropColumn(
                name: "MaGioiThieu",
                table: "NguoiDungs");

            migrationBuilder.DropColumn(
                name: "NguoiGioiThieuId",
                table: "NguoiDungs");

            migrationBuilder.DropColumn(
                name: "SoNguoiDaGioiThieu",
                table: "NguoiDungs");

            migrationBuilder.DropColumn(
                name: "TongChiTieu",
                table: "NguoiDungs");

            migrationBuilder.DropColumn(
                name: "MaLoaiCha",
                table: "LoaiSanPhams");

            migrationBuilder.DropColumn(
                name: "ChiDanhChoKhachMoi",
                table: "KhuyenMais");

            migrationBuilder.DropColumn(
                name: "GiaTriDonToiThieu",
                table: "KhuyenMais");

            migrationBuilder.DropColumn(
                name: "GiamToiDa",
                table: "KhuyenMais");

            migrationBuilder.DropColumn(
                name: "HienThiTrangChu",
                table: "KhuyenMais");

            migrationBuilder.DropColumn(
                name: "HinhAnhQuaTang",
                table: "KhuyenMais");

            migrationBuilder.DropColumn(
                name: "LoaiKhuyenMai",
                table: "KhuyenMais");

            migrationBuilder.DropColumn(
                name: "MaLoaiSanPhamApDung",
                table: "KhuyenMais");

            migrationBuilder.DropColumn(
                name: "MoTa",
                table: "KhuyenMais");

            migrationBuilder.DropColumn(
                name: "NgayBatDau",
                table: "KhuyenMais");

            migrationBuilder.DropColumn(
                name: "QuaTangKem",
                table: "KhuyenMais");

            migrationBuilder.DropColumn(
                name: "TenChuongTrinh",
                table: "KhuyenMais");

            migrationBuilder.DropColumn(
                name: "ChieuDaiTrangPhucCm",
                table: "GoiYKichCos");

            migrationBuilder.DropColumn(
                name: "MaSanPham",
                table: "GoiYKichCos");

            migrationBuilder.DropColumn(
                name: "RongVaiTrangPhucCm",
                table: "GoiYKichCos");

            migrationBuilder.DropColumn(
                name: "VongEoTrangPhucCm",
                table: "GoiYKichCos");

            migrationBuilder.DropColumn(
                name: "VongHongTrangPhucCm",
                table: "GoiYKichCos");

            migrationBuilder.DropColumn(
                name: "VongNgucTrangPhucCm",
                table: "GoiYKichCos");

            migrationBuilder.DropColumn(
                name: "DaGuiNhacNho",
                table: "GioHangs");

            migrationBuilder.DropColumn(
                name: "MaVoucherCuuGio",
                table: "GioHangs");

            migrationBuilder.DropColumn(
                name: "NgayCapNhat",
                table: "GioHangs");

            migrationBuilder.DropColumn(
                name: "NgayGuiNhacNho",
                table: "GioHangs");

            migrationBuilder.DropColumn(
                name: "SoLanNhacNho",
                table: "GioHangs");

            migrationBuilder.DropColumn(
                name: "ChietKhauVip",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "DiemSuDung",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "DonViVanChuyen",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "LichSuVanChuyen",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "MaGiaoDichThanhToan",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "MaVanDon",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "NhanVienGiaoHang",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "PhiGiaoHang",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "PhuongXa",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "QuaTangKem",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "QuanHuyen",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "SoTienGiamDiem",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "SoTienGiamVip",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "TinhThanh",
                table: "DonHangs");

            migrationBuilder.DropColumn(
                name: "CanNang",
                table: "DanhGias");

            migrationBuilder.DropColumn(
                name: "ChieuCao",
                table: "DanhGias");

            migrationBuilder.DropColumn(
                name: "DoVuaVan",
                table: "DanhGias");

            migrationBuilder.DropColumn(
                name: "HinhAnh",
                table: "DanhGias");

            migrationBuilder.DropColumn(
                name: "SizeDaMua",
                table: "DanhGias");

            migrationBuilder.DropColumn(
                name: "AnhTextureVaiUrl",
                table: "BienTheSanPhams");

            migrationBuilder.DropColumn(
                name: "MaMauHex",
                table: "BienTheSanPhams");

            migrationBuilder.AlterColumn<int>(
                name: "MaNguoiDung",
                table: "GoiYKichCos",
                type: "int",
                nullable: false,
                defaultValue: 0,
                oldClrType: typeof(int),
                oldType: "int",
                oldNullable: true);

            migrationBuilder.AlterColumn<int>(
                name: "MaBienThe",
                table: "GoiYKichCos",
                type: "int",
                nullable: false,
                defaultValue: 0,
                oldClrType: typeof(int),
                oldType: "int",
                oldNullable: true);
        }
    }
}
