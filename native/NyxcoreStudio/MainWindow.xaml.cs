using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.UI;
using Microsoft.UI.Dispatching;
using Microsoft.UI.Windowing;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Media.Animation;
using Nyxcore.Studio.Services;
using Windows.System;
using WinRT.Interop;
using DispatcherQueue = Microsoft.UI.Dispatching.DispatcherQueue;
using DispatcherQueueTimer = Microsoft.UI.Dispatching.DispatcherQueueTimer;

namespace Nyxcore.Studio;

/// <summary>
/// The Studio window. This file has the window lifecycle, live stream, status and top bar;
/// the Studio tab, Library tab and dialogs live in the other MainWindow.*.cs files.
/// </summary>
public sealed partial class MainWindow : Window
{
    private readonly ApiClient _api;
    private readonly int _parentPid;
    private readonly DispatcherQueue _ui;
    private AppWindow _appWindow = null!;
    private IntPtr _hwnd;
    private bool _quitting;
    private bool _hidden;
    private DispatcherQueueTimer? _exitTimer;
    private CancellationTokenSource? _streamCts;

    // How long the window may sit hidden in the tray before this process exits to free its memory.
    private static readonly TimeSpan HiddenExitDelay = TimeSpan.FromSeconds(15);

    // ------------------------------------------------------------------ state
    private HashSet<int> _selectedZones = new() { 0, 1, 2, 3 };
    private List<int[]> _zoneColors = new() { new[] { 255, 0, 80 }, new[] { 0, 200, 255 }, new[] { 140, 0, 255 }, new[] { 0, 255, 170 } };
    private string _owner = "NYXCORE";
    private bool _olsRunning = true;
    private int? _olsPid;
    private string _effect = "Static";
    private double _speed = 1.0;
    private double _brightness = 1.0;
    private string _activeProfile = "";
    private List<string> _effectsList = new();
    private List<JsonObject> _profilesData = new();
    private List<string> _studioProfiles = new();
    private string _profileFilter = "";
    private string _effectFilter = "";
    private bool _closeToTray = true;
    private bool _autostart;
    private List<string> _exclusiveEffects = new() { "Apex Overdrive", "Vanguard Protocol", "Eclipse Protocol", "Rift Engine", "Dragonfire", "Target Lock",
        "Solar Duel", "Toxin Strand", "Maelstrom", "Ascension", "Rebirth" };
    // Effects that stay dark until a key is pressed (Surprise me skips them); the Library payload sends the current list.
    private List<string> _eventDrivenEffects = new() { "Echo Chamber", "Shockwave" };
    private Dictionary<string, string> _exclusiveOwners = new()
    {
        ["Apex Overdrive"] = "Apex Vanguard", ["Eclipse Protocol"] = "Phantom Eclipse", ["Rift Engine"] = "Dimension Rift",
        ["Dragonfire"] = "Dragon's Breath", ["Target Lock"] = "Zone Hunter",
        ["Solar Duel"] = "Twin Suns", ["Toxin Strand"] = "Venom Helix", ["Maelstrom"] = "Leviathan's Wake",
        ["Ascension"] = "Celestial Throne", ["Rebirth"] = "Phoenix Ascendant",
    };

    public MainWindow(ApiClient api, int parentPid)
    {
        _api = api;
        _parentPid = parentPid;
        _ui = DispatcherQueue.GetForCurrentThread();
        InitializeComponent();

        SetupWindow();
        BuildChrome();
        SetupStudio();
        SetupLibrary();
        WatchEngine();

        Root.AddHandler(UIElement.KeyDownEvent, new KeyEventHandler(OnRootKeyDown), true);
        Root.AddHandler(UIElement.KeyUpEvent, new KeyEventHandler(OnRootKeyUp), true);
        Root.SizeChanged += (_, e) => OnWindowSized(e.NewSize.Width, e.NewSize.Height);

        Perf.Start(_ui);
        ConnectStream();
        _ = FetchStatus();
        _ = StartupLoadAndWarmUp();
    }

    /// <summary>Load the Library, then lay out and render whichever tab is hidden once, off screen, so the
    /// first switch between Studio and Library doesn't stall. Layout alone isn't enough: most of that
    /// first-switch stall (~0.8 s for the Studio tab) is its first render, not its layout.</summary>
    private async Task StartupLoadAndWarmUp()
    {
        await LoadLibrary();
        await Task.Delay(400);  // let the first frames of the visible tab render first
        _ui.TryEnqueue(Microsoft.UI.Dispatching.DispatcherQueuePriority.Low, WarmUpHiddenView);
    }

    private bool _warmedUp;

    private void WarmUpHiddenView()
    {
        if (_warmedUp) return;
        _warmedUp = true;
        try
        {
            bool library = _view == "library";
            var hidden = library ? (FrameworkElement)StudioView : LibraryView;
            if (hidden.Visibility == Visibility.Visible) return;
            if (!library) RenderLibrary();
            // Render it for real for a few frames, at full opacity so nothing in it can be skipped,
            // but moved far outside the window and hidden from clicks and screen readers.
            var shift = new TranslateTransform { X = -100000 };
            var oldTransform = hidden.RenderTransform;
            hidden.RenderTransform = shift;
            hidden.IsHitTestVisible = false;
            Microsoft.UI.Xaml.Automation.AutomationProperties.SetAccessibilityView(hidden, Microsoft.UI.Xaml.Automation.Peers.AccessibilityView.Raw);
            hidden.Visibility = Visibility.Visible;
            using (Perf.Measure("WarmUpLayout")) hidden.UpdateLayout();
            Perf.MeasureUntilIdle(_ui, "WarmUpIdle");

            int frames = 0;
            void Restore()
            {
                // Leave it hidden again unless the user switched tabs meanwhile (SetView owns Visibility then).
                if (_view == (library ? "library" : "studio")) hidden.Visibility = Visibility.Collapsed;
                hidden.RenderTransform = oldTransform;
                hidden.IsHitTestVisible = true;
                hidden.ClearValue(Microsoft.UI.Xaml.Automation.AutomationProperties.AccessibilityViewProperty);
            }
            void OnFrame(object? s, object e)
            {
                // A couple of frames: the first builds the visuals, the next ones settle text and images.
                if (++frames < 3 && _view == (library ? "library" : "studio")) return;
                Microsoft.UI.Xaml.Media.CompositionTarget.Rendering -= OnFrame;
                Restore();
            }
            Microsoft.UI.Xaml.Media.CompositionTarget.Rendering += OnFrame;
        }
        catch (Exception e) { Log.Error("WarmUpHiddenView", e); }
    }

    // =================================================================== window

    private void SetupWindow()
    {
        _hwnd = WindowNative.GetWindowHandle(this);
        _appWindow = AppWindow;
        try { Native.SetCurrentProcessExplicitAppUserModelID("nyxcore.keyboard.rgb.studio.v1"); } catch { }
        try { _appWindow.SetIcon(System.IO.Path.Combine(AppContext.BaseDirectory, "Assets", "nyxcore.ico")); } catch { }
        _appWindow.Title = "NYXCORE";

        if (AppWindowTitleBar.IsCustomizationSupported())
        {
            var tb = _appWindow.TitleBar;
            var bg = Ui.Hex("#0B0D12");
            tb.BackgroundColor = bg;
            tb.InactiveBackgroundColor = bg;
            tb.ButtonBackgroundColor = bg;
            tb.ButtonInactiveBackgroundColor = bg;
            tb.ForegroundColor = Ui.Hex("#E9EDF4");
            tb.InactiveForegroundColor = Ui.Hex("#6E778A");
            tb.ButtonForegroundColor = Ui.Hex("#E9EDF4");
            tb.ButtonInactiveForegroundColor = Ui.Hex("#6E778A");
            tb.ButtonHoverBackgroundColor = Ui.Hex("#181C25");
            tb.ButtonHoverForegroundColor = Ui.Hex("#FFFFFF");
            tb.ButtonPressedBackgroundColor = Ui.Hex("#212633");
        }

        if (_appWindow.Presenter is OverlappedPresenter p)
        {
            // The minimum is in screen pixels: scale the 900 x 620 layout minimum to the display's DPI
            // (at 125 % it was 720 x 496, too small for the top bar and the Studio cards).
            double scale = 1.0;
            try { uint dpi = Native.GetDpiForWindow(_hwnd); if (dpi > 0) scale = dpi / 96.0; } catch { }
            p.PreferredMinimumWidth = (int)Math.Round(900 * scale);
            p.PreferredMinimumHeight = (int)Math.Round(620 * scale);
            p.Maximize();
        }

        _appWindow.Closing += OnClosing;
        _appWindow.Changed += (_, e) =>
        {
            if (!e.DidPresenterChange && !e.DidVisibilityChange) return;
            bool minimized = _appWindow.Presenter is OverlappedPresenter op && op.State == OverlappedPresenterState.Minimized;
            // No live preview while minimized or hidden: nothing to draw, so no frames.
            if (minimized || !_appWindow.IsVisible) DisconnectStream();
            else if (!_hidden) ConnectStream();
        };

        // The engine (or a second launch) asks us to come forward or to close.
        StartEventListener(App.ShowEvent, () => ShowFromTray());
        StartEventListener(App.QuitEvent, () => ExitNow());
    }

    private void StartEventListener(EventWaitHandle? handle, Action action)
    {
        if (handle == null) return;
        var t = new Thread(() =>
        {
            while (!_quitting)
            {
                try
                {
                    if (handle.WaitOne(500)) _ui.TryEnqueue(() => action());
                }
                catch { return; }
            }
        }) { IsBackground = true, Name = "studio-event" };
        t.Start();
    }

    /// <summary>The engine started this window: when it exits (Quit from the tray, a crash), so do we.</summary>
    private void WatchEngine()
    {
        if (_parentPid <= 0) return;
        _ = Task.Run(async () =>
        {
            try
            {
                using var parent = Process.GetProcessById(_parentPid);
                await parent.WaitForExitAsync();
            }
            catch { /* already gone */ }
            _ui.TryEnqueue(ExitNow);
        });
    }

    private void OnClosing(AppWindow sender, AppWindowClosingEventArgs args)
    {
        if (_quitting) return;
        args.Cancel = true;
        if (_closeToTray) HideToTray();
        else _ = QuitApp();
    }

    /// <summary>Hide the window; the lighting keeps running in the tray. The process exits a little later to free memory.</summary>
    private void HideToTray()
    {
        _hidden = true;
        DisconnectStream();
        _appWindow.Hide();
        _exitTimer?.Stop();
        _exitTimer = _ui.CreateTimer();
        _exitTimer.Interval = HiddenExitDelay;
        _exitTimer.IsRepeating = false;
        _exitTimer.Tick += (_, _) => { if (_hidden) ExitNow(); };
        _exitTimer.Start();
    }

    private void ShowFromTray()
    {
        if (_quitting) return;
        _exitTimer?.Stop();
        bool wasHidden = _hidden;
        _hidden = false;
        _appWindow.Show(true);
        if (_appWindow.Presenter is OverlappedPresenter p)
        {
            if (p.State == OverlappedPresenterState.Minimized) p.Restore();
        }
        Activate();
        Native.SetForegroundWindow(_hwnd);
        ConnectStream();
        if (wasHidden) _ = FetchStatus();
    }

    private async Task QuitApp()
    {
        // Gone from the screen at once; the engine hands the keyboard back to OMEN Light Studio
        // before it answers, then this process exits.
        _hidden = true;
        DisconnectStream();
        try { _appWindow.Hide(); } catch { }
        try
        {
            var quit = _api.PostAsync("/api/app/quit");
            await Task.WhenAny(quit, Task.Delay(TimeSpan.FromSeconds(4)));
        }
        catch { }
        ExitNow();
    }

    private void ExitNow()
    {
        if (_quitting) return;
        _quitting = true;
        DisconnectStream();
        // Drop the show event first so the engine starts a fresh Studio next time instead of signalling this one.
        try { App.ShowEvent?.Dispose(); } catch { }
        try { App.QuitEvent?.Dispose(); } catch { }
        try { Close(); } catch { }
        Environment.Exit(0);
    }

    private void OnWindowSized(double width, double height)
    {
        Keyboard.SetDensity(height + 32);
        double wheel = Math.Clamp(Math.Min(width * 0.08, (height + 32) * 0.15), 104, 150);
        Wheel.Width = Wheel.Height = wheel;
        BrandSub.Visibility = width < 1100 ? Visibility.Collapsed : Visibility.Visible;
        bool narrowActions = width < 1320;
        foreach (var b in new[] { BtnSettings, BtnHide, BtnQuit }) SetIconOnly(b, narrowActions);
        StatusText.Visibility = width < 1100 ? Visibility.Collapsed : Visibility.Visible;
        bool tabIconsOnly = width < 1300;  // wider: at ~1230 the Library label was cut off
        SetIconOnly(TabStudio, tabIconsOnly);
        SetIconOnly(TabLibrary, tabIconsOnly);
        FitProfilesGrid();
    }

    private static void SetIconOnly(Button b, bool iconOnly)
    {
        if (b.Content is StackPanel sp && sp.Children.Count > 1)
            sp.Children[1].Visibility = iconOnly ? Visibility.Collapsed : Visibility.Visible;
    }

    // =================================================================== live stream

    private void ConnectStream()
    {
        if (_streamCts != null || _quitting) return;
        var cts = new CancellationTokenSource();
        _streamCts = cts;
        _ = Task.Run(async () =>
        {
            while (!cts.IsCancellationRequested)
            {
                try
                {
                    await _api.RunStreamAsync(msg => _ui.TryEnqueue(() => OnStreamMessage(msg)), cts.Token);
                }
                catch (OperationCanceledException) { }
                catch (Exception) { /* engine busy or restarting: retry */ }
                if (!cts.IsCancellationRequested) await Task.Delay(1500);
            }
        });
    }

    private void DisconnectStream()
    {
        _streamCts?.Cancel();
        _streamCts = null;
    }

    private void OnStreamMessage(JsonObject data)
    {
        using var perfScope = Perf.Measure("OnStreamMessage");
        Perf.StreamMessage();
        var type = data.Str("type");
        if (type == "frame")
        {
            var colors = data.Colors("colors");
            if (colors.Count >= 4) Keyboard.UpdateLighting(colors);
        }
        else if (type == "owner")
        {
            if (data.Has("ols_pid")) _olsPid = (int)data.Num("ols_pid");
            UpdateHandoverDisplay(data.Str("owner"), data.Has("ols_running") ? data.Bool("ols_running") : _olsRunning);
        }
        else if (type == "init")
        {
            UpdateFullUiState(data);
        }
    }

    // =================================================================== status

    private async Task FetchStatus()
    {
        try
        {
            var data = await _api.GetAsync("/api/status");
            if (data == null) return;
            if (!string.IsNullOrEmpty(data.Str("active_profile")) && string.IsNullOrEmpty(_activeProfile))
                _activeProfile = data.Str("active_profile");
            UpdateFullUiState(data);
        }
        catch (Exception e)
        {
            Log.Error("FetchStatus", e);
        }
    }

    private void UpdateFullUiState(JsonObject data)
    {
        using var perfScope = Perf.Measure("UpdateFullUiState");
        if (data.Has("owner")) _owner = data.Str("owner");
        if (data.Has("ols_running")) _olsRunning = data.Bool("ols_running");
        if (data.Has("ols_pid")) _olsPid = (int)data.Num("ols_pid");
        var zc = data.Colors("zone_colors");
        if (zc.Count >= 4) _zoneColors = zc;
        if (data.Has("effect")) _effect = data.Str("effect");
        if (data.Has("speed")) _speed = data.Num("speed", 1);
        if (data.Has("brightness")) _brightness = data.Num("brightness", 1);

        UpdateHandoverDisplay(_owner, _olsRunning);

        if (data.Has("speed")) SetSpeedUi(_speed);
        if (data.Has("brightness")) SetBrightnessUi(_brightness);

        var excl = data.Strings("exclusive_effects");
        if (excl.Count > 0)
        {
            _exclusiveEffects = excl.Concat(new[] { "Vanguard Protocol" }).ToList();
            var owners = data.Map("exclusive_owners");
            if (owners.Count > 0) _exclusiveOwners = owners;
        }
        var effects = data.Strings("effects_list");
        if (effects.Count > 0) _effectsList = effects;
        var studio = data.Strings("studio_profiles");
        if (studio.Count > 0) _studioProfiles = studio;
        if (_effectsList.Count > 0) RenderEffectsList();

        var pd = data.Objects("profiles_data");
        if (pd.Count > 0) _profilesData = pd;
        if (_profilesData.Count > 0) RenderProfilesList();

        UpdateZoneSwatches();
        var active = _selectedZones.Count == 1 ? _zoneColors[_selectedZones.First()] : _zoneColors[0];
        Wheel.SetColor(active[0], active[1], active[2]);
        UpdateHexInput(active[0], active[1], active[2]);

        if (data.Has("autostart")) _autostart = data.Bool("autostart");
        if (data.Has("close_to_tray")) _closeToTray = data.Bool("close_to_tray");

        var live = data.Colors("live_colors");
        Keyboard.UpdateLighting(live.Count >= 4 ? live : _zoneColors);
        MarkActiveEffect(_effect);
    }

    private static bool IsNyxcoreOwner(string owner)
    {
        var s = (owner ?? "").ToUpperInvariant();
        return s.Contains("NYXCORE") || s.Contains("OMENFLUX") || s.Contains("OMENPULSE") || s.Contains("OMENGLOW") || s.Contains("STANDALONE");
    }

    private void UpdateHandoverDisplay(string owner, bool olsRunning)
    {
        _owner = owner;
        _olsRunning = olsRunning;
        bool inControl = IsNyxcoreOwner(owner);
        SetOwnerSegment(BtnTakeControl, inControl, "NxAccent", "NxAccentInk");
        SetOwnerSegment(BtnReleaseOls, !inControl, "NxBlue", null);

        string pid = _olsPid is int p && p > 0 ? $" (PID {p})" : "";
        string dotKey;
        if ((owner ?? "").ToUpperInvariant().Contains("STANDALONE"))
        {
            dotKey = "NxText3";
            StatusText.Text = "Light Studio not running";
            ToolTipService.SetToolTip(StatusPill, "OMEN Light Studio isn't running, so NYXCORE drives the keyboard on its own.");
        }
        else if (inControl)
        {
            dotKey = "NxWarn";
            StatusText.Text = "Light Studio paused";
            ToolTipService.SetToolTip(StatusPill, $"OMEN Light Studio's background service is paused while NYXCORE is in control{pid}.");
        }
        else
        {
            dotKey = "NxOk";
            StatusText.Text = "Light Studio in control";
            ToolTipService.SetToolTip(StatusPill, $"OMEN Light Studio is driving the keyboard{pid}.");
        }
        var dot = (SolidColorBrush)Ui.Res(dotKey);
        StatusDot.Fill = dot;
        StatusDotRing.Fill = dotKey == "NxText3" ? null : new SolidColorBrush(Ui.Rgb(dot.Color.R, dot.Color.G, dot.Color.B, 41));
    }

    private static void SetOwnerSegment(Button b, bool active, string bgKey, string? fgKey)
    {
        if (active)
        {
            b.Background = Ui.Res(bgKey);
            b.BorderBrush = Ui.Res(bgKey);
            b.Foreground = fgKey != null ? Ui.Res(fgKey) : Ui.Solid("#0A1A33");
        }
        else
        {
            b.Background = new SolidColorBrush(Colors.Transparent);
            b.BorderBrush = new SolidColorBrush(Colors.Transparent);
            b.Foreground = Ui.Res("NxText2");
        }
    }

    private async Task TakeControl()
    {
        try
        {
            var data = await _api.PostAsync("/api/handover/take");
            if (data == null) throw new InvalidOperationException("no response");
            _olsPid = data.Has("ols_pid") ? (int)data.Num("ols_pid") : null;
            UpdateHandoverDisplay(data.Str("owner", "NYXCORE"), data.Has("ols_running") ? data.Bool("ols_running") : _olsRunning);
            if (data.Has("success") && !data.Bool("success")) Toast("Couldn't take control of the keyboard", "error");
            else Toast("NYXCORE is in control");
        }
        catch { Toast("Couldn't take control of the keyboard", "error"); }
    }

    private async Task ReleaseToOls()
    {
        try
        {
            if (!_olsRunning) Toast("Starting OMEN Light Studio…");
            var data = await _api.PostAsync("/api/handover/release");
            if (data == null) throw new InvalidOperationException("no response");
            _olsPid = data.Has("ols_pid") ? (int)data.Num("ols_pid") : null;
            UpdateHandoverDisplay(data.Str("owner"), data.Has("ols_running") ? data.Bool("ols_running") : _olsRunning);
            if (data.Has("success") && data.Bool("success")) Toast("Handed control to OMEN Light Studio");
            else Toast(data.Str("error", "OMEN Light Studio couldn't take over, so NYXCORE kept control."), "error");
        }
        catch { Toast("Couldn't hand control to OMEN Light Studio", "error"); }
    }

    // =================================================================== chrome

    private void BuildChrome()
    {
        TabStudio.Content = Ui.IconLabel(TabStudio, "keyboard", "Studio", 15, 7);
        TabLibrary.Content = Ui.IconLabel(TabLibrary, "grid", "Library", 15, 7);
        TabStudio.Click += (_, _) => SetView("studio");
        TabLibrary.Click += (_, _) => SetView("library");

        BtnTakeControl.Content = Ui.IconLabel(BtnTakeControl, "bolt", "NYXCORE", 16, 7);
        BtnReleaseOls.Content = Ui.IconLabel(BtnReleaseOls, "swap", "Light Studio", 16, 7);
        BtnTakeControl.Click += async (_, _) => await TakeControl();
        BtnReleaseOls.Click += async (_, _) => await ReleaseToOls();

        BtnSettings.Content = Ui.IconLabel(BtnSettings, "sliders", "Settings");
        BtnHide.Content = Ui.IconLabel(BtnHide, "tray", "Hide to tray");
        BtnQuit.Content = Ui.IconLabel(BtnQuit, "power", "Quit");
        BtnSettings.Click += (_, _) => OpenSettings();
        BtnHide.Click += (_, _) => HideToTray();
        BtnQuit.Click += async (_, _) =>
        {
            bool ok = await ConfirmDialog("Quit NYXCORE?", "Lighting effects stop and control goes back to OMEN Light Studio.", "Quit");
            if (ok) await QuitApp();
        };
        BtnQuit.PointerEntered += (_, _) => BtnQuit.Foreground = Ui.Res("NxDanger");
        BtnQuit.PointerExited += (_, _) => BtnQuit.Foreground = Ui.Res("NxText2");
        foreach (var b in new[] { BtnSettings, BtnHide })
        {
            var btn = b;
            btn.PointerEntered += (_, _) => btn.Foreground = Ui.Res("NxText");
            btn.PointerExited += (_, _) => btn.Foreground = Ui.Res("NxText2");
        }
        UpdateHandoverDisplay(_owner, _olsRunning);
    }

    private string _view = "studio";

    private void SetView(string view)
    {
        using var perfScope = Perf.Measure("SetView:" + view);
        Perf.MeasureUntilIdle(_ui, "SetViewIdle:" + view);
        _view = view;
        bool library = view == "library";
        StudioView.Visibility = library ? Visibility.Collapsed : Visibility.Visible;
        LibraryView.Visibility = library ? Visibility.Visible : Visibility.Collapsed;
        SetSegment(TabStudio, !library, accentIcon: true);
        SetSegment(TabLibrary, library, accentIcon: true);
        if (library)
        {
            if (!_libLoaded) _ = LoadLibrary();
            else RenderLibrary();
        }
        else
        {
            FitProfilesGrid();
        }
    }

    /// <summary>Segmented-control look: the active segment is a raised surface-3 pill.</summary>
    private static void SetSegment(Button b, bool active, bool accentIcon = false)
    {
        b.Background = active ? Ui.Res("NxSurface3") : new SolidColorBrush(Colors.Transparent);
        b.BorderBrush = active ? Ui.Res("NxBorderStrong") : new SolidColorBrush(Colors.Transparent);
        b.Foreground = active ? Ui.Res("NxText") : Ui.Res("NxText2");
        if (accentIcon && b.Content is StackPanel sp && sp.Children.Count > 0 && sp.Children[0] is Viewbox vb
            && vb.Child is Canvas c && c.Children[0] is Microsoft.UI.Xaml.Shapes.Path path)
        {
            if (active) path.Stroke = Ui.Res("NxAccent");
            else path.SetBinding(Microsoft.UI.Xaml.Shapes.Shape.StrokeProperty,
                new Microsoft.UI.Xaml.Data.Binding { Source = b, Path = new PropertyPath("Foreground") });
        }
    }

    // =================================================================== toasts

    private const int MaxToasts = 3;
    private readonly List<Border> _liveToasts = new();

    private void Toast(string message, string kind = "info")
    {
        // The same message already showing (e.g. clicking a locked effect again) isn't stacked twice.
        if (_liveToasts.Any(t => t.Tag as string == message)) return;

        // At most three at once: the oldest makes room for the newest.
        while (_liveToasts.Count >= MaxToasts) DismissToast(_liveToasts[0], fast: true);

        var border = new Border
        {
            Tag = message,
            Padding = new Thickness(14, 9, 14, 9),
            CornerRadius = new CornerRadius(10),
            Background = Ui.Res("NxSurface3"),
            BorderThickness = new Thickness(1),
            BorderBrush = kind switch
            {
                "success" => Ui.Solid("#7334D399"),
                "error" => Ui.Solid("#8CFB7185"),
                _ => Ui.Res("NxBorderStrong"),
            },
            Child = new TextBlock
            {
                Text = message,
                FontSize = 12.5,
                FontWeight = Ui.SemiBold,
                Foreground = kind == "error" ? Ui.Solid("#FFD5DC") : Ui.Res("NxText"),
                TextWrapping = TextWrapping.Wrap,
                MaxWidth = 560,
            },
            Opacity = 0,
            RenderTransform = new TranslateTransform { Y = 6 },
            HorizontalAlignment = HorizontalAlignment.Center,  // centred in the stack
        };
        _liveToasts.Add(border);
        ToastRegion.Children.Add(border);
        Animate(border, 1, 0);
        RunLater(2600, () => DismissToast(border, fast: false));
    }

    private void DismissToast(Border toast, bool fast)
    {
        if (!_liveToasts.Remove(toast)) return;  // already going
        if (fast)
        {
            ToastRegion.Children.Remove(toast);
            return;
        }
        Animate(toast, 0, 6);
        RunLater(250, () => ToastRegion.Children.Remove(toast));
    }

    // One-shot timers are held here until they fire: a DispatcherQueueTimer nothing references
    // can be garbage collected before it ticks (toasts then stayed on screen for good).
    private readonly HashSet<DispatcherQueueTimer> _pendingTimers = new();

    private void RunLater(int ms, Action action)
    {
        var timer = _ui.CreateTimer();
        timer.Interval = TimeSpan.FromMilliseconds(ms);
        timer.IsRepeating = false;
        timer.Tick += (t, _) =>
        {
            t.Stop();
            _pendingTimers.Remove(t);
            action();
        };
        _pendingTimers.Add(timer);
        timer.Start();
    }

    private static void Animate(UIElement el, double opacity, double y)
    {
        var sb = new Storyboard();
        var fade = new DoubleAnimation { To = opacity, Duration = TimeSpan.FromMilliseconds(200) };
        Storyboard.SetTarget(fade, el);
        Storyboard.SetTargetProperty(fade, "Opacity");
        sb.Children.Add(fade);
        if (el.RenderTransform is TranslateTransform tt)
        {
            var move = new DoubleAnimation { To = y, Duration = TimeSpan.FromMilliseconds(200) };
            Storyboard.SetTarget(move, tt);
            Storyboard.SetTargetProperty(move, "Y");
            sb.Children.Add(move);
        }
        sb.Begin();
    }

    // =================================================================== typing lights the keys

    private static readonly Dictionary<VirtualKey, string> KeyCodes = BuildKeyCodes();

    private static Dictionary<VirtualKey, string> BuildKeyCodes()
    {
        var d = new Dictionary<VirtualKey, string>
        {
            [VirtualKey.Escape] = "Escape", [VirtualKey.Delete] = "Delete", [VirtualKey.Snapshot] = "PrintScreen",
            [(VirtualKey)192] = "Backquote", [(VirtualKey)189] = "Minus", [(VirtualKey)187] = "Equal", [VirtualKey.Back] = "Backspace",
            [VirtualKey.Insert] = "Insert", [VirtualKey.Home] = "Home", [VirtualKey.PageUp] = "PageUp", [VirtualKey.Tab] = "Tab",
            [(VirtualKey)219] = "BracketLeft", [(VirtualKey)221] = "BracketRight", [(VirtualKey)220] = "Backslash",
            [VirtualKey.Pause] = "Pause", [VirtualKey.End] = "End", [VirtualKey.PageDown] = "PageDown", [VirtualKey.CapitalLock] = "CapsLock",
            [(VirtualKey)186] = "Semicolon", [(VirtualKey)222] = "Quote", [VirtualKey.Enter] = "Enter", [VirtualKey.Shift] = "ShiftLeft",
            [VirtualKey.LeftShift] = "ShiftLeft", [VirtualKey.RightShift] = "ShiftRight", [(VirtualKey)188] = "Comma", [(VirtualKey)190] = "Period",
            [(VirtualKey)191] = "Slash", [VirtualKey.Control] = "ControlLeft", [VirtualKey.LeftControl] = "ControlLeft",
            [VirtualKey.RightControl] = "ControlRight", [VirtualKey.Menu] = "AltLeft", [VirtualKey.LeftMenu] = "AltLeft",
            [VirtualKey.RightMenu] = "AltRight", [VirtualKey.LeftWindows] = "MetaLeft", [VirtualKey.Space] = "Space",
            [VirtualKey.Application] = "ContextMenu", [VirtualKey.Up] = "ArrowUp", [VirtualKey.Down] = "ArrowDown",
            [VirtualKey.Left] = "ArrowLeft", [VirtualKey.Right] = "ArrowRight",
        };
        for (int i = 0; i < 12; i++) d[VirtualKey.F1 + i] = "F" + (i + 1);
        for (int i = 0; i < 10; i++) d[VirtualKey.Number0 + i] = "Digit" + i;
        for (char ch = 'A'; ch <= 'Z'; ch++) d[(VirtualKey)ch] = "Key" + ch;
        return d;
    }

    private void OnRootKeyDown(object sender, KeyRoutedEventArgs e)
    {
        if (KeyCodes.TryGetValue(e.Key, out var code)) Keyboard.PressKey(code, true);
        if (e.Key == VirtualKey.Escape && ModalLayer.Visibility == Visibility.Visible)
        {
            CloseModal(false);
            e.Handled = true;
        }
    }

    private void OnRootKeyUp(object sender, KeyRoutedEventArgs e)
    {
        if (KeyCodes.TryGetValue(e.Key, out var code)) Keyboard.PressKey(code, false);
    }
}
