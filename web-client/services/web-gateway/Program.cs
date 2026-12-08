using System.Net.WebSockets;
using Mir2.WebGateway;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();
string? localAssetRoot = Environment.GetEnvironmentVariable("MIR2_ASSET_ROOT");
if (!string.IsNullOrWhiteSpace(localAssetRoot) && Directory.Exists(localAssetRoot))
{
    app.UseStaticFiles(new StaticFileOptions
    {
        FileProvider = new Microsoft.Extensions.FileProviders.PhysicalFileProvider(Path.GetFullPath(localAssetRoot))
    });
}
string? localWebRoot = Environment.GetEnvironmentVariable("MIR2_WEB_ROOT");
if (!string.IsNullOrWhiteSpace(localWebRoot) && Directory.Exists(localWebRoot))
{
    var files = new Microsoft.Extensions.FileProviders.PhysicalFileProvider(Path.GetFullPath(localWebRoot));
    app.UseDefaultFiles(new DefaultFilesOptions { FileProvider = files });
    app.UseStaticFiles(new StaticFileOptions { FileProvider = files });
}
app.UseWebSockets(new WebSocketOptions { KeepAliveInterval = TimeSpan.FromSeconds(20) });
app.MapGet("/health", () => Results.Json(new { status = "ready", protocol = 1 }));
app.Map("/ws", async context =>
{
    if (!context.WebSockets.IsWebSocketRequest) { context.Response.StatusCode = 400; return; }
    string origin = context.Request.Headers.Origin.ToString();
    string[] allowed = (Environment.GetEnvironmentVariable("MIR2_WEB_ORIGINS") ?? "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:18800,http://localhost:18800").Split(',');
    if (origin.Length > 0 && !allowed.Contains(origin)) { context.Response.StatusCode = 403; return; }
    using var socket = await context.WebSockets.AcceptWebSocketAsync();
    using var session = new GatewaySession(socket);
    await session.Run(context.RequestAborted);
});
app.Run();
