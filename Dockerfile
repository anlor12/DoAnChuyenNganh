FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src

COPY DoAnCoSo/DoAnCoSo.csproj DoAnCoSo/
RUN dotnet restore DoAnCoSo/DoAnCoSo.csproj

COPY DoAnCoSo/ DoAnCoSo/
WORKDIR /src/DoAnCoSo
RUN dotnet publish DoAnCoSo.csproj -c Release -o /app/publish /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS final
WORKDIR /app

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

EXPOSE 8080

COPY --from=build /app/publish .
RUN mkdir -p /app/App_Data/DataProtection-Keys /app/wwwroot/images

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD curl -fsS http://localhost:8080/health/live || exit 1

ENTRYPOINT ["dotnet", "DoAnCoSo.dll"]
