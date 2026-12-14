using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Nodes;

namespace Nyxcore.Studio.Services;

/// <summary>Small helpers to read the API's JSON loosely, the way the page's JavaScript did.</summary>
public static class Json
{
    public static string Str(this JsonNode? n, string key, string fallback = "")
    {
        try { return n?[key]?.GetValue<string>() ?? fallback; } catch { return n?[key]?.ToString() ?? fallback; }
    }

    public static double Num(this JsonNode? n, string key, double fallback = 0)
    {
        try { return n?[key]?.GetValue<double>() ?? fallback; }
        catch
        {
            try { return n?[key]?.GetValue<int>() ?? fallback; } catch { return fallback; }
        }
    }

    public static bool Bool(this JsonNode? n, string key, bool fallback = false)
    {
        try { return n?[key]?.GetValue<bool>() ?? fallback; } catch { return fallback; }
    }

    public static bool Has(this JsonNode? n, string key) => n is JsonObject o && o.ContainsKey(key) && o[key] != null;

    public static List<string> Strings(this JsonNode? n, string key)
    {
        if (n?[key] is not JsonArray arr) return new List<string>();
        return arr.Select(x => x?.ToString() ?? "").ToList();
    }

    public static List<JsonObject> Objects(this JsonNode? n, string key)
    {
        if (n?[key] is not JsonArray arr) return new List<JsonObject>();
        return arr.OfType<JsonObject>().ToList();
    }

    /// <summary>[[r,g,b], ...] as int arrays.</summary>
    public static List<int[]> Colors(this JsonNode? n, string key)
    {
        var list = new List<int[]>();
        if (n?[key] is not JsonArray arr) return list;
        foreach (var c in arr)
        {
            if (c is not JsonArray rgb || rgb.Count < 3) continue;
            list.Add(new[] { ToInt(rgb[0]), ToInt(rgb[1]), ToInt(rgb[2]) });
        }
        return list;
    }

    public static int ToInt(JsonNode? v)
    {
        if (v == null) return 0;
        try { return v.GetValue<int>(); }
        catch
        {
            try { return (int)System.Math.Round(v.GetValue<double>()); } catch { return 0; }
        }
    }

    public static JsonArray ColorsNode(IEnumerable<int[]> colors)
    {
        var arr = new JsonArray();
        foreach (var c in colors) arr.Add(new JsonArray(c[0], c[1], c[2]));
        return arr;
    }

    public static Dictionary<string, string> Map(this JsonNode? n, string key)
    {
        var d = new Dictionary<string, string>();
        if (n?[key] is JsonObject o)
            foreach (var kv in o) d[kv.Key] = kv.Value?.ToString() ?? "";
        return d;
    }
}
