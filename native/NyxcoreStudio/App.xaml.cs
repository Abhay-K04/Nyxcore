using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
using Microsoft.UI.Xaml;
using Nyxcore.Studio.Services;

namespace Nyxcore.Studio;

/// <summary>
/// NYXCORE Studio. The NYXCORE engine (NYXCORE.exe / main.py) starts this app and passes the
/// local API port and per-launch token in the environment. Started on its own (no token),
/// it starts the engine instead, which then opens the Studio.
/// </summary>
public partial class App : Application
{
    public const string ShowEventName = @"Local\NYXCORE.WinUI.Show";
    public const string QuitEventName = @"Local\NYXCORE.WinUI.Quit";

    private MainWindow? _window;
    public static EventWaitHandle? ShowEvent { get; private set; }
    public static EventWaitHandle? QuitEvent { get; private set; }

    public App()
    {
        InitializeComponent();
        UnhandledException += (_, e) =>
        {
            Log.Error("Unhandled", e.Exception);
            e.Handled = true;
        };
    }

    protected override void OnLaunched(LaunchActivatedEventArgs args)
    {
        // Already open? Ask that window to come forward and leave.
        if (EventWaitHandle.TryOpenExisting(ShowEventName, out var existing))
        {
            existing.Set();
            existing.Dispose();
            Environment.Exit(0);
            return;
        }

        var token = Environment.GetEnvironmentVariable("NYXCORE_API_TOKEN");
        if (string.IsNullOrEmpty(token))
        {
            StartEngineInstead();
            Environment.Exit(0);
            return;
        }
        int port = int.TryParse(Environment.GetEnvironmentVariable("NYXCORE_API_PORT"), out var p) ? p : 54321;
        int parentPid = int.TryParse(Environment.GetEnvironmentVariable("NYXCORE_PARENT_PID"), out var pp) ? pp : 0;

        ShowEvent = new EventWaitHandle(false, EventResetMode.AutoReset, ShowEventName);
        QuitEvent = new EventWaitHandle(false, EventResetMode.AutoReset, QuitEventName);

        var api = new ApiClient(port, token);
        _window = new MainWindow(api, parentPid);
        _window.Activate();
    }

    /// <summary>Launched directly (Start menu, Explorer): run the engine, which opens the Studio with its token.</summary>
    private static void StartEngineInstead()
    {
        try
        {
            var dir = AppContext.BaseDirectory;
            foreach (var candidate in new[]
                     {
                         Path.Combine(dir, "..", "NYXCORE.exe"),
                         Path.Combine(dir, "NYXCORE.exe"),
                     })
            {
                var full = Path.GetFullPath(candidate);
                if (File.Exists(full))
                {
                    Process.Start(new ProcessStartInfo(full) { UseShellExecute = true, WorkingDirectory = Path.GetDirectoryName(full)! });
                    return;
                }
            }
            Native.MessageBox("NYXCORE Studio opens from NYXCORE. Start NYXCORE from its shortcut or tray icon.", "NYXCORE");
        }
        catch (Exception e)
        {
            Log.Error("StartEngineInstead", e);
        }
    }
}
