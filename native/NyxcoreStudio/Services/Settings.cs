using System;
using System.IO;
using System.Text.Json.Nodes;

namespace Nyxcore.Studio.Services;

/// <summary>The Studio's own view preferences (last tab), in %LOCALAPPDATA%\OmenFLUX\studio.json.</summary>
internal static class Settings
{
    private static readonly string FilePath = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "OmenFLUX", "studio.json");

    private static JsonObject Load()
    {
        try { return JsonNode.Parse(File.ReadAllText(FilePath)) as JsonObject ?? new JsonObject(); }
        catch { return new JsonObject(); }
    }

    public static string Get(string key, string fallback = "") => Load().Str(key, fallback);

    public static void Set(string key, string value)
    {
        try
        {
            var o = Load();
            o[key] = value;
            Directory.CreateDirectory(Path.GetDirectoryName(FilePath)!);
            File.WriteAllText(FilePath, o.ToJsonString());
        }
        catch { /* a preference that can't be saved isn't worth an error */ }
    }
}
