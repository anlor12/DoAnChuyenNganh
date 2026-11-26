# syntax=docker/dockerfile:1

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src

# Copy csproj and restore first to leverage Docker layer caching
COPY DoAnCoSo/DoAnCoSo.csproj DoAnCoSo/
RUN dotnet restore DoAnCoSo/DoAnCoSo.csproj

# Copy source and publish Release build
COPY DoAnCoSo/ DoAnCoSo/
WORKDIR /src/DoAnCoSo
RUN dotnet publish DoAnCoSo.csproj -c Release -o /app/publish --no-restore /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS final
WORKDIR /app

ENV ASPNETCORE_ENVIRONMENT=Production
ENV DOTNET_EnableDiagnostics=0

COPY --from=build /app/publish .
RUN mkdir -p /app/App_Data/DataProtection-Keys /app/wwwroot/images

# Railway injects dynamic PORT at runtime; fallback to 8080 locally
EXPOSE 8080

ENTRYPOINT ["sh", "-c", "ASPNETCORE_URLS=http://0.0.0.0:${PORT:-8080} exec dotnet DoAnCoSo.dll"]
