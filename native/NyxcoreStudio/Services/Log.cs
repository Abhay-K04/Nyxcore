using System;
using System.IO;

namespace Nyxcore.Studio.Services;

/// <summary>Errors go to %APPDATA%\OmenFLUX\studio_error.log, next to the engine's own logs.</summary>
internal static class Log
{
    private static readonly object Gate = new();

    public static void Error(string where, Exception? e)
    {
        try
        {
            var dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "OmenFLUX");
            Directory.CreateDirectory(dir);
            lock (Gate)
            {
                File.AppendAllText(Path.Combine(dir, "studio_error.log"),
                    $"\n--- {where} AT {DateTime.Now:yyyy-MM-dd HH:mm:ss} ---\n{e}\n");
            }
        }
        catch
        {
            // Logging must never take the UI down.
        }
    }
}
