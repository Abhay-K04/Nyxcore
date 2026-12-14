using System;
using System.IO;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;

namespace Nyxcore.Studio.Services;

/// <summary>
/// The NYXCORE engine's local API (127.0.0.1 only). Every call carries the per-launch token
/// in the X-OmenFlux-Token header; the live stream (Server-Sent Events) does too.
/// </summary>
public sealed class ApiClient : IDisposable
{
    public const string TokenHeader = "X-OmenFlux-Token";
    private readonly HttpClient _http;
    private readonly HttpClient _stream;

    public ApiClient(int port, string token)
    {
        var baseUri = new Uri($"http://127.0.0.1:{port}/");
        var handler = new SocketsHttpHandler { UseProxy = false, PooledConnectionLifetime = TimeSpan.FromMinutes(5) };
        _http = new HttpClient(handler) { BaseAddress = baseUri, Timeout = TimeSpan.FromSeconds(10) };
        _http.DefaultRequestHeaders.Add(TokenHeader, token);
        _stream = new HttpClient(new SocketsHttpHandler { UseProxy = false }) { BaseAddress = baseUri, Timeout = Timeout.InfiniteTimeSpan };
        _stream.DefaultRequestHeaders.Add(TokenHeader, token);
    }

    public async Task<JsonObject?> GetAsync(string path)
    {
        using var res = await _http.GetAsync(path.TrimStart('/'));
        return await ReadJson(res);
    }

    /// <summary>POST JSON. Error answers (400, 409...) still return their JSON body, like fetch() did.</summary>
    public async Task<JsonObject?> PostAsync(string path, JsonObject? body = null)
    {
        using var content = new StringContent((body ?? new JsonObject()).ToJsonString(), Encoding.UTF8, "application/json");
        using var res = await _http.PostAsync(path.TrimStart('/'), content);
        return await ReadJson(res);
    }

    /// <summary>Fire-and-forget POST (errors are ignored).</summary>
    public void Post(string path, JsonObject? body = null)
    {
        _ = Task.Run(async () =>
        {
            try { await PostAsync(path, body); } catch { /* ignored */ }
        });
    }

    private static async Task<JsonObject?> ReadJson(HttpResponseMessage res)
    {
        var text = await res.Content.ReadAsStringAsync();
        if (string.IsNullOrWhiteSpace(text)) return null;
        try { return JsonNode.Parse(text) as JsonObject; }
        catch { return null; }
    }

    /// <summary>
    /// Read the live stream until cancelled or the engine goes away. Each "data:" message is passed
    /// to onMessage on the calling thread pool. Returns when the stream ends.
    /// </summary>
    public async Task RunStreamAsync(Action<JsonObject> onMessage, CancellationToken ct)
    {
        using var req = new HttpRequestMessage(HttpMethod.Get, "api/stream");
        req.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("text/event-stream"));
        using var res = await _stream.SendAsync(req, HttpCompletionOption.ResponseHeadersRead, ct);
        res.EnsureSuccessStatusCode();
        await using var body = await res.Content.ReadAsStreamAsync(ct);
        using var reader = new StreamReader(body, Encoding.UTF8);
        using var reg = ct.Register(() => { try { body.Dispose(); } catch { } });
        var data = new StringBuilder();
        while (!ct.IsCancellationRequested)
        {
            var line = await reader.ReadLineAsync(ct);
            if (line == null) break;
            if (line.Length == 0)
            {
                if (data.Length > 0)
                {
                    try
                    {
                        if (JsonNode.Parse(data.ToString()) is JsonObject msg) onMessage(msg);
                    }
                    catch (Exception e) { Log.Error("SSE parse", e); }
                    data.Clear();
                }
                continue;
            }
            if (line.StartsWith("data:", StringComparison.Ordinal))
            {
                if (data.Length > 0) data.Append('\n');
                data.Append(line.AsSpan(5).TrimStart());
            }
        }
    }

    public void Dispose()
    {
        _http.Dispose();
        _stream.Dispose();
    }
}
