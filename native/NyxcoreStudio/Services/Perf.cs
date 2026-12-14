using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using Microsoft.UI.Dispatching;

namespace Nyxcore.Studio.Services;

/// <summary>
/// Optional UI-thread timing (set NYXCORE_PERF=1 in the engine's environment). Every 2 s it appends
/// one line to %APPDATA%\OmenFLUX\studio_perf.log: the longest UI-thread stall seen by a 16 ms
/// heartbeat, how many stalls passed 50 ms, and the time spent in each named piece of UI work.
/// Off by default: then every call here is a cheap no-op.
/// </summary>
internal static class Perf
{
    public static readonly bool Enabled = Environment.GetEnvironmentVariable("NYXCORE_PERF") == "1";

    private static readonly Dictionary<string, (int Count, double Ms, double Max)> Scopes = new();
    private static readonly Stopwatch Clock = Stopwatch.StartNew();
    private static double _lastBeat, _maxStall, _lastFlush;
    private static int _stalls50, _beats, _streamMsgs;
    private static DispatcherQueueTimer? _timer;

    public static void Start(DispatcherQueue ui)
    {
        if (!Enabled || _timer != null) return;
        _timer = ui.CreateTimer();
        _timer.Interval = TimeSpan.FromMilliseconds(16);
        _timer.IsRepeating = true;
        _lastBeat = _lastFlush = Clock.Elapsed.TotalMilliseconds;
        _timer.Tick += (_, _) => Beat();
        _timer.Start();
    }

    public static void StreamMessage()
    {
        if (Enabled) _streamMsgs++;
    }

    /// <summary>Count an event (listed as a scope with no time).</summary>
    public static void Count(string name)
    {
        if (!Enabled) return;
        Scopes.TryGetValue(name, out var s);
        Scopes[name] = (s.Count + 1, s.Ms, s.Max);
    }

    /// <summary>Time from now until the UI thread is idle again (a Low-priority callback runs).</summary>
    public static void MeasureUntilIdle(DispatcherQueue ui, string name)
    {
        if (!Enabled) return;
        double start = Clock.Elapsed.TotalMilliseconds;
        ui.TryEnqueue(DispatcherQueuePriority.Low, () =>
        {
            double ms = Clock.Elapsed.TotalMilliseconds - start;
            Scopes.TryGetValue(name, out var s);
            Scopes[name] = (s.Count + 1, s.Ms + ms, Math.Max(s.Max, ms));
        });
    }

    public static Scope Measure(string name) => Enabled ? new Scope(name, Clock.Elapsed.TotalMilliseconds) : default;

    public readonly struct Scope : IDisposable
    {
        private readonly string? _name;
        private readonly double _start;

        public Scope(string name, double start)
        {
            _name = name;
            _start = start;
        }

        public void Dispose()
        {
            if (_name == null) return;
            double ms = Clock.Elapsed.TotalMilliseconds - _start;
            Scopes.TryGetValue(_name, out var s);
            Scopes[_name] = (s.Count + 1, s.Ms + ms, Math.Max(s.Max, ms));
        }
    }

    private static void Beat()
    {
        double now = Clock.Elapsed.TotalMilliseconds;
        double gap = now - _lastBeat;
        _lastBeat = now;
        _beats++;
        double stall = gap - 16;
        if (stall > _maxStall) _maxStall = stall;
        if (gap > 50) _stalls50++;
        if (now - _lastFlush < 2000) return;

        var proc = Process.GetCurrentProcess();
        var parts = string.Join(", ", Scopes.OrderByDescending(kv => kv.Value.Ms)
            .Select(kv => $"\"{kv.Key}\": [{kv.Value.Count}, {kv.Value.Ms:0.0}, {kv.Value.Max:0.0}]"));
        var line = $"{{\"t\": \"{DateTime.Now:HH:mm:ss.fff}\", \"window_ms\": {now - _lastFlush:0}, \"beats\": {_beats}, " +
                   $"\"max_stall_ms\": {_maxStall:0.0}, \"stalls_over_50ms\": {_stalls50}, \"stream_msgs\": {_streamMsgs}, " +
                   $"\"cpu_ms\": {proc.TotalProcessorTime.TotalMilliseconds:0}, \"ws_mb\": {proc.WorkingSet64 / 1048576.0:0.0}, " +
                   $"\"scopes\": {{{parts}}}}}\n";
        _lastFlush = now;
        _maxStall = 0;
        _stalls50 = _beats = _streamMsgs = 0;
        Scopes.Clear();
        try
        {
            var dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "OmenFLUX");
            File.AppendAllText(Path.Combine(dir, "studio_perf.log"), line);
        }
        catch { }
    }
}
