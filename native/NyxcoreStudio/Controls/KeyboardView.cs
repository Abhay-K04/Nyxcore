using System;
using System.Collections.Generic;
using Microsoft.UI;
using Microsoft.UI.Text;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Shapes;
using Nyxcore.Studio.Services;
using Windows.Foundation;
using Windows.UI;

namespace Nyxcore.Studio.Controls;

/// <summary>
/// The HP OMEN 16 keyboard preview: tenkeyless 4-zone layout with nav column, inverted-T arrows,
/// zone-coloured key edges and underglow that follow the live lighting, and the palm rest badges.
/// Clicking a key selects its zone (and pokes reactive effects); typing lights the keys.
/// </summary>
public sealed class KeyboardView : UserControl
{
    // [label, code, width units, zone (-1 = gap/spacer), special, sub icon]
    private static readonly (string Label, string Code, double W, int Zone, string Special, string Sub)[][] Layout =
    {
        new[]
        {
            ("ESC", "Escape", 1.0, 1, "fkey", ""), ("F1", "F1", 1.0, 1, "fkey", "⧉"), ("F2", "F2", 1.0, 1, "fkey", "🔅"),
            ("F3", "F3", 1.0, 1, "fkey", "🔆"), ("F4", "F4", 1.0, 1, "fkey", "⌨"), ("F5", "F5", 1.0, 2, "fkey", "🔇"),
            ("F6", "F6", 1.0, 2, "fkey", "🔉"), ("F7", "F7", 1.0, 2, "fkey", "🔊"), ("F8", "F8", 1.0, 2, "fkey", "⏮"),
            ("F9", "F9", 1.0, 2, "fkey", "⏯"), ("F10", "F10", 1.0, 2, "fkey", "⏭"), ("F11", "F11", 1.0, 3, "fkey", "🔒"),
            ("F12", "F12", 1.0, 3, "fkey", "⊞"), ("⏻", "Power", 1.0, 3, "power-key", ""), ("DELETE", "Delete", 1.0, 3, "fkey", ""),
            ("", "", 0.4, -1, "gap", ""),
            ("◆", "OmenKey", 1.0, 3, "omen-key", ""), ("🖩", "LaunchCalculator", 1.0, 3, "calc-key", ""), ("PRT SC", "PrintScreen", 1.0, 3, "fkey", ""),
        },
        new[]
        {
            ("`", "Backquote", 1.0, 1, "dual", "~"), ("1", "Digit1", 1.0, 1, "dual", "!"), ("2", "Digit2", 1.0, 1, "dual", "@"),
            ("3", "Digit3", 1.0, 1, "dual", "#"), ("4", "Digit4", 1.0, 1, "dual", "$"), ("5", "Digit5", 1.0, 2, "dual", "%"),
            ("6", "Digit6", 1.0, 2, "dual", "^"), ("7", "Digit7", 1.0, 2, "dual", "&"), ("8", "Digit8", 1.0, 2, "dual", "*"),
            ("9", "Digit9", 1.0, 2, "dual", "("), ("0", "Digit0", 1.0, 2, "dual", ")"), ("-", "Minus", 1.0, 3, "dual", "_"),
            ("=", "Equal", 1.0, 3, "dual", "+"), ("BACKSPACE", "Backspace", 2.0, 3, "backspace-key", "⟵"),
            ("", "", 0.4, -1, "gap", ""),
            ("INSERT", "Insert", 1.0, 3, "nav-key", ""), ("HOME", "Home", 1.0, 3, "nav-key", ""), ("PG UP", "PageUp", 1.0, 3, "nav-key", ""),
        },
        new[]
        {
            ("TAB", "Tab", 1.5, 1, "tab-key", "⇥"), ("Q", "KeyQ", 1.0, 1, "", ""), ("W", "KeyW", 1.0, 0, "wasd", ""),
            ("E", "KeyE", 1.0, 1, "", ""), ("R", "KeyR", 1.0, 2, "", ""), ("T", "KeyT", 1.0, 2, "", ""), ("Y", "KeyY", 1.0, 2, "", ""),
            ("U", "KeyU", 1.0, 2, "", ""), ("I", "KeyI", 1.0, 2, "", ""), ("O", "KeyO", 1.0, 2, "", ""), ("P", "KeyP", 1.0, 3, "", ""),
            ("[", "BracketLeft", 1.0, 3, "dual", "{"), ("]", "BracketRight", 1.0, 3, "dual", "}"), ("\\", "Backslash", 1.5, 3, "dual", "|"),
            ("", "", 0.4, -1, "gap", ""),
            ("PAUSE", "Pause", 1.0, 3, "nav-key", ""), ("END", "End", 1.0, 3, "nav-key", ""), ("PG DN", "PageDown", 1.0, 3, "nav-key", ""),
        },
        new[]
        {
            ("CAPS LOCK", "CapsLock", 1.75, 1, "caps-key", ""), ("A", "KeyA", 1.0, 0, "wasd", ""), ("S", "KeyS", 1.0, 0, "wasd", ""),
            ("D", "KeyD", 1.0, 0, "wasd", ""), ("F", "KeyF", 1.0, 2, "tactile", ""), ("G", "KeyG", 1.0, 2, "", ""),
            ("H", "KeyH", 1.0, 2, "", ""), ("J", "KeyJ", 1.0, 2, "tactile", ""), ("K", "KeyK", 1.0, 2, "", ""),
            ("L", "KeyL", 1.0, 2, "", ""), (";", "Semicolon", 1.0, 3, "dual", ":"), ("'", "Quote", 1.0, 3, "dual", "\""),
            ("ENTER", "Enter", 2.25, 3, "enter-key", "↵"),
            ("", "", 0.4, -1, "gap", ""), ("", "", 3.0, -1, "spacer", ""),
        },
        new[]
        {
            ("SHIFT", "ShiftLeft", 2.25, 1, "shift-key", "⇧"), ("Z", "KeyZ", 1.0, 1, "", ""), ("X", "KeyX", 1.0, 1, "", ""),
            ("C", "KeyC", 1.0, 1, "", ""), ("V", "KeyV", 1.0, 2, "", ""), ("B", "KeyB", 1.0, 2, "", ""), ("N", "KeyN", 1.0, 2, "", ""),
            ("M", "KeyM", 1.0, 2, "", ""), (",", "Comma", 1.0, 2, "dual", "<"), (".", "Period", 1.0, 2, "dual", ">"),
            ("/", "Slash", 1.0, 3, "dual", "?"), ("SHIFT", "ShiftRight", 2.75, 3, "shift-key", "⇧"),
            ("", "", 0.4, -1, "gap", ""), ("", "", 1.0, -1, "spacer", ""), ("↑", "ArrowUp", 1.0, 3, "arrow-key", ""), ("", "", 1.0, -1, "spacer", ""),
        },
        new[]
        {
            ("CTRL", "ControlLeft", 1.25, 1, "mod-key", ""), ("FN", "FnLeft", 1.25, 1, "mod-key", ""), ("⊞", "MetaLeft", 1.25, 1, "win-key", ""),
            ("ALT", "AltLeft", 1.25, 1, "mod-key", ""), ("", "Space", 6.0, 2, "space-key", ""), ("ALT", "AltRight", 1.0, 2, "mod-key", ""),
            ("≡", "ContextMenu", 1.0, 2, "mod-key", ""), ("FN", "FnRight", 1.0, 3, "mod-key", ""), ("CTRL", "ControlRight", 1.0, 3, "mod-key", ""),
            ("", "", 0.4, -1, "gap", ""),
            ("←", "ArrowLeft", 1.0, 3, "arrow-key", ""), ("↓", "ArrowDown", 1.0, 3, "arrow-key", ""), ("→", "ArrowRight", 1.0, 3, "arrow-key", ""),
        },
    };

    private const double Gap = 3.5;

    // One brush of each kind per zone, shared by all its keys: a colour change is 12 brush updates.
    // They are composition brushes: changing a XAML SolidColorBrush redraws every key that uses it
    // (about 270 rounded borders, 60 times a second, a whole CPU core); these only update the GPU colour.
    private readonly LiveColorBrush[] _zone = new LiveColorBrush[4];
    private readonly LiveColorBrush[] _zoneGlow = new LiveColorBrush[4];
    private readonly LiveColorBrush[] _zoneUnder = new LiveColorBrush[4];
    private readonly GradientStop[][] _underglowStops = new GradientStop[4][];

    private readonly Dictionary<string, KeyCap> _keys = new();
    private readonly List<KeyCap>[] _zoneKeys = { new(), new(), new(), new() };
    private readonly List<Grid> _rows = new();
    private readonly Path _grille = new() { Height = 7, IsHitTestVisible = false };
    private readonly Border _touchpad;
    private readonly Grid _palmrest;

    // Smooth preview: glide from the shown colours to each new frame over about one frame interval.
    private readonly double[][] _shown = { new double[] { 255, 0, 80 }, new double[] { 0, 200, 255 }, new double[] { 140, 0, 255 }, new double[] { 0, 255, 170 } };
    private double[][] _from = new double[4][];
    private double[][] _target = new double[4][];
    private DateTime _tweenStart;
    private double _tweenMs;
    private DateTime _lastUpdate = DateTime.MinValue;
    private double _interval;
    private bool _ticking;
    private DateTime _lastApply;
    private const double MinStepMs = 30;

    private HashSet<int> _selected = new() { 0, 1, 2, 3 };
    private double _keyHeight = 34, _fnHeight = 22;

    public event Action<int>? ZoneClicked;

    public KeyboardView()
    {
        for (int z = 0; z < 4; z++)
        {
            _zone[z] = new LiveColorBrush();
            _zoneGlow[z] = new LiveColorBrush();
            _zoneUnder[z] = new LiveColorBrush();
            _from[z] = (double[])_shown[z].Clone();
            _target[z] = (double[])_shown[z].Clone();
        }

        var chassis = new Border
        {
            Background = Ui.Solid("#0B0D13"),
            BorderBrush = Ui.Solid("#1FFFFFFF"),
            BorderThickness = new Thickness(1),
            CornerRadius = new CornerRadius(11),
            Padding = new Thickness(12, 8, 12, 6),
        };
        var inner = new Grid();
        chassis.Child = inner;

        // Underglow: four soft radial lights behind the keys, one per zone.
        var glow = new Grid { Opacity = 0.22, Margin = new Thickness(-12, -8, -12, -6), IsHitTestVisible = false };
        (double X, double Rx)[] spots = { (0.12, 0.34), (0.38, 0.30), (0.62, 0.30), (0.88, 0.34) };
        for (int z = 0; z < 4; z++)
        {
            var c0 = new GradientStop { Offset = 0 };
            var c1 = new GradientStop { Offset = 0.7 };
            _underglowStops[z] = new[] { c0, c1 };
            var brush = new RadialGradientBrush
            {
                Center = new Point(spots[z].X, 0.55),
                GradientOrigin = new Point(spots[z].X, 0.55),
                RadiusX = spots[z].Rx,
                RadiusY = 0.9,
                MappingMode = BrushMappingMode.RelativeToBoundingBox,
            };
            brush.GradientStops.Add(c0);
            brush.GradientStops.Add(c1);
            glow.Children.Add(new Rectangle { Fill = brush });
        }
        inner.Children.Add(glow);

        var stack = new StackPanel();
        inner.Children.Add(stack);

        _grille.Fill = Ui.Solid("#38FFFFFF");
        _grille.Margin = new Thickness(0, 0, 0, 6);
        _grille.Opacity = 0.75;
        stack.Children.Add(_grille);

        var matrix = new StackPanel { Spacing = Gap };
        for (int r = 0; r < Layout.Length; r++)
        {
            var row = new Grid { ColumnSpacing = Gap };
            int col = 0;
            foreach (var k in Layout[r])
            {
                row.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(k.W, GridUnitType.Star) });
                if (k.Zone >= 0)
                {
                    var cap = new KeyCap(this, k.Label, k.Code, k.Zone, k.Special, k.Sub, r == 0);
                    Grid.SetColumn(cap, col);
                    row.Children.Add(cap);
                    _keys[k.Code] = cap;
                    _zoneKeys[k.Zone].Add(cap);
                }
                col++;
            }
            _rows.Add(row);
            matrix.Children.Add(row);
        }
        stack.Children.Add(matrix);

        // Palm rest: B&O mark, touchpad, spec badges.
        _palmrest = new Grid { Margin = new Thickness(0, 4, 0, 0), Padding = new Thickness(0, 4, 0, 0), MinHeight = 28, BorderBrush = Ui.Solid("#0FFFFFFF"), BorderThickness = new Thickness(0, 1, 0, 0) };
        _palmrest.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        _palmrest.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
        _palmrest.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        var brand = new TextBlock
        {
            Text = "BANG & OLUFSEN",
            FontSize = 7.5,
            FontWeight = FontWeights.Bold,
            CharacterSpacing = 160,
            Foreground = Ui.Solid("#47FFFFFF"),
            VerticalAlignment = VerticalAlignment.Center,
            Margin = new Thickness(2, 0, 0, 0),
        };
        _palmrest.Children.Add(brand);
        _touchpad = new Border
        {
            Width = 140,
            Height = 22,
            Margin = new Thickness(8, 0, 8, 0),
            Background = Ui.Solid("#990D1018"),
            BorderBrush = Ui.Solid("#14FFFFFF"),
            BorderThickness = new Thickness(1),
            CornerRadius = new CornerRadius(4),
        };
        Grid.SetColumn(_touchpad, 1);
        _palmrest.Children.Add(_touchpad);
        var badges = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 6, HorizontalAlignment = HorizontalAlignment.Right, VerticalAlignment = VerticalAlignment.Center, Margin = new Thickness(8, 0, 4, 0) };
        // Spec badges: one shape for all three (brand accent bar, small maker line, bold product line).
        badges.Children.Add(Badge("#FF5A1F", "AMD", "RYZEN 7"));
        badges.Children.Add(Badge("#76B900", "NVIDIA", "GEFORCE RTX"));
        badges.Children.Add(Badge("#00E5FF", "DISPLAY", "165 Hz"));
        // On narrow windows the badges shrink as a group instead of running under the touchpad.
        var badgeFit = new Viewbox { Child = badges, StretchDirection = StretchDirection.DownOnly, HorizontalAlignment = HorizontalAlignment.Right, VerticalAlignment = VerticalAlignment.Center };
        Grid.SetColumn(badgeFit, 2);
        _palmrest.Children.Add(badgeFit);
        stack.Children.Add(_palmrest);

        Content = chassis;
        SizeChanged += (_, _) => DrawGrille();
        ApplyColors();
        ApplyHeights();
    }

    // ----------------------------------------------------------------- public

    public void SetSelectedZones(IEnumerable<int> zones)
    {
        _selected = new HashSet<int>(zones);
        bool single = _selected.Count < 4;
        for (int z = 0; z < 4; z++)
            foreach (var k in _zoneKeys[z]) k.SetSelected(single && _selected.Contains(z));
    }

    /// <summary>Key heights for the window height (the page's 900px / 760px breakpoints).</summary>
    public void SetDensity(double windowHeight)
    {
        (double key, double fn, double pad) = windowHeight > 900 ? (40.0, 25.0, 28.0) : windowHeight > 760 ? (34.0, 22.0, 22.0) : (29.0, 19.0, 20.0);
        if (key == _keyHeight && fn == _fnHeight) return;
        _keyHeight = key;
        _fnHeight = fn;
        _touchpad.Height = pad;
        _grille.Visibility = windowHeight > 760 ? Visibility.Visible : Visibility.Collapsed;
        ApplyHeights();
    }

    public void UpdateLighting(IList<int[]> colors)
    {
        if (colors.Count < 4) return;
        var now = DateTime.UtcNow;
        double gap = (now - _lastUpdate).TotalMilliseconds;
        _lastUpdate = now;
        if (gap < 600) _interval = _interval > 0 ? _interval * 0.8 + gap * 0.2 : gap;
        double dur = gap >= 600 ? 220 : Math.Min(320, Math.Max(16, _interval * 1.15));
        for (int z = 0; z < 4; z++)
        {
            _from[z] = (double[])_shown[z].Clone();
            _target[z] = new double[] { Math.Clamp(colors[z][0], 0, 255), Math.Clamp(colors[z][1], 0, 255), Math.Clamp(colors[z][2], 0, 255) };
        }
        _tweenStart = now;
        _tweenMs = dur;
        if (!_ticking)
        {
            _ticking = true;
            CompositionTarget.Rendering += OnRendering;
        }
    }

    /// <summary>Light a key as if it was pressed (physical typing).</summary>
    public void PressKey(string code, bool down)
    {
        if (_keys.TryGetValue(code, out var k)) k.SetPressed(down);
    }

    // ----------------------------------------------------------------- internals

    internal Brush ZoneBrush(int z) => _zone[z];
    internal Brush ZoneGlow(int z) => _zoneGlow[z];
    internal Brush ZoneUnder(int z) => _zoneUnder[z];
    internal void OnKeyClicked(int zone) => ZoneClicked?.Invoke(zone);

    private void OnRendering(object? sender, object e)
    {
        using var perfScope = Perf.Measure("KeyboardTween");
        double p = _tweenMs > 0 ? Math.Min(1, (DateTime.UtcNow - _tweenStart).TotalMilliseconds / _tweenMs) : 1;
        // Every redraw of the keyboard costs the compositor several ms of CPU: glide at about 30 steps
        // a second (the last step always lands) instead of every display frame.
        var now = DateTime.UtcNow;
        if (p < 1 && (now - _lastApply).TotalMilliseconds < MinStepMs) return;
        _lastApply = now;
        double t = p * p * (3 - 2 * p);  // smoothstep
        for (int z = 0; z < 4; z++)
            for (int k = 0; k < 3; k++)
                _shown[z][k] = _from[z][k] + (_target[z][k] - _from[z][k]) * t;
        ApplyColors();
        if (p >= 1)
        {
            // Settled: stop drawing until the next frame arrives.
            CompositionTarget.Rendering -= OnRendering;
            _ticking = false;
        }
    }

    private void ApplyColors()
    {
        for (int z = 0; z < 4; z++)
        {
            int r = (int)Math.Round(_shown[z][0]), g = (int)Math.Round(_shown[z][1]), b = (int)Math.Round(_shown[z][2]);
            var c = Ui.Rgb(r, g, b);
            if (_zone[z].Color == c) continue;
            _zone[z].Color = c;
            _zoneGlow[z].Color = Ui.Rgb(r, g, b, 217);
            _zoneUnder[z].Color = Ui.Rgb(r, g, b, 71);
            _underglowStops[z][0].Color = c;
            _underglowStops[z][1].Color = Ui.Rgb(r, g, b, 0);
        }
    }

    private void ApplyHeights()
    {
        for (int r = 0; r < _rows.Count; r++)
            foreach (var child in _rows[r].Children)
                if (child is KeyCap cap) cap.Height = r == 0 ? _fnHeight : _keyHeight;
    }

    private void DrawGrille()
    {
        double w = ActualWidth - 26;
        if (w <= 0) return;
        var group = new GeometryGroup();
        for (double x = 2.5; x < w; x += 5)
        {
            group.Children.Add(new EllipseGeometry { Center = new Point(x, 2.5), RadiusX = 0.75, RadiusY = 0.75 });
            if (((int)(x / 5)) % 2 == 0)
                group.Children.Add(new EllipseGeometry { Center = new Point(x + 2.5, 5), RadiusX = 0.7, RadiusY = 0.7 });
        }
        _grille.Data = group;
    }

    private static Brush Vertical(params (string Hex, double Offset)[] stops)
    {
        var g = new LinearGradientBrush { StartPoint = new Point(0.5, 0), EndPoint = new Point(0.5, 1) };
        foreach (var (hex, o) in stops) g.GradientStops.Add(new GradientStop { Color = Ui.Hex(hex), Offset = o });
        return g;
    }

    private static Brush Diagonal(params (string Hex, double Offset)[] stops)
    {
        var g = new LinearGradientBrush { StartPoint = new Point(0, 0), EndPoint = new Point(1, 1) };
        foreach (var (hex, o) in stops) g.GradientStops.Add(new GradientStop { Color = Ui.Hex(hex), Offset = o });
        return g;
    }

    /// <summary>
    /// A palm-rest spec badge: dark glass plate with a glowing accent bar on the left, the maker in
    /// small spaced caps over the product in bold caps. Fixed height and normal line metrics, so no
    /// line is ever clipped.
    /// </summary>
    private static Border Badge(string accent, string maker, string product)
    {
        var a = Ui.Hex(accent);
        var grid = new Grid { ColumnSpacing = 6 };
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });

        var bar = new Border
        {
            Width = 3,
            CornerRadius = new CornerRadius(1.5),
            Margin = new Thickness(0, 4, 0, 4),
            Background = Vertical((accent, 0), ("#" + "99" + accent.TrimStart('#'), 1)),
        };
        grid.Children.Add(bar);

        var text = new StackPanel { VerticalAlignment = VerticalAlignment.Center, Spacing = 0 };
        text.Children.Add(new TextBlock
        {
            Text = maker,
            FontSize = 7,
            FontWeight = FontWeights.Bold,
            FontFamily = Ui.Font("NxFontDisplay"),
            CharacterSpacing = 180,
            Foreground = new SolidColorBrush(a),
            TextLineBounds = TextLineBounds.Tight,
            Margin = new Thickness(0, 0, 0, 3),
        });
        text.Children.Add(new TextBlock
        {
            Text = product,
            FontSize = 9.5,
            FontWeight = FontWeights.Black,
            FontFamily = Ui.Font("NxFontDisplay"),
            CharacterSpacing = 50,
            Foreground = Ui.Solid("#F2F5FA"),
            TextLineBounds = TextLineBounds.Tight,
        });
        Grid.SetColumn(text, 1);
        grid.Children.Add(text);

        return new Border
        {
            Height = 26,
            MinWidth = 64,
            Background = Vertical(("#1E2331", 0), ("#0F121A", 1)),
            BorderBrush = Diagonal(("#" + "80" + accent.TrimStart('#'), 0), ("#1FFFFFFF", 0.55), ("#14FFFFFF", 1)),
            BorderThickness = new Thickness(1),
            CornerRadius = new CornerRadius(4),
            Padding = new Thickness(5, 0, 8, 0),
            Child = grid,
            VerticalAlignment = VerticalAlignment.Center,
        };
    }

    /// <summary>One keycap: dark chiclet with a zone-coloured lower edge and a faint zone glow.</summary>
    private sealed class KeyCap : Grid
    {
        private static readonly Brush BodyBrush = Vertical(("#222736", 0), ("#12151F", 1));
        private static readonly Brush BodyHover = Vertical(("#2C3246", 0), ("#181C28", 1));
        private static readonly Brush BodyWasd = Vertical(("#262C3D", 0), ("#151824", 1));
        private static readonly Brush BodyPressed = Ui.Solid("#0E1017");

        private readonly KeyboardView _owner;
        private readonly int _zone;
        private readonly bool _wasd;
        private readonly Border _glow = new() { CornerRadius = new CornerRadius(6.5), BorderThickness = new Thickness(2), Margin = new Thickness(-2), IsHitTestVisible = false };
        private readonly Border _body = new() { CornerRadius = new CornerRadius(4.5) };
        private readonly Border _outline = new() { CornerRadius = new CornerRadius(7), BorderThickness = new Thickness(2), Margin = new Thickness(-3), Visibility = Visibility.Collapsed, IsHitTestVisible = false };
        private readonly CompositeTransform _scale = new();
        private bool _hover, _pressed;

        public KeyCap(KeyboardView owner, string label, string code, int zone, string special, string sub, bool fnRow)
        {
            _owner = owner;
            _zone = zone;
            _wasd = special == "wasd";
            RenderTransformOrigin = new Point(0.5, 0.5);
            RenderTransform = _scale;

            _glow.BorderBrush = _wasd ? owner.ZoneGlow(zone) : owner.ZoneUnder(zone);
            _glow.Opacity = _wasd ? 0.55 : 0.6;
            Children.Add(_glow);

            _body.Background = _wasd ? BodyWasd : BodyBrush;
            _body.BorderBrush = _wasd ? Ui.Solid("#E6FFFFFF") : Ui.Solid("#14FFFFFF");
            _body.BorderThickness = new Thickness(_wasd ? 1.5 : 1);
            Children.Add(_body);

            Children.Add(new Border
            {
                Height = 2.5,
                VerticalAlignment = VerticalAlignment.Bottom,
                CornerRadius = new CornerRadius(0, 0, 4.5, 4.5),
                Background = owner.ZoneBrush(zone),
                IsHitTestVisible = false,
            });

            var content = new StackPanel { HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center, Spacing = 1, IsHitTestVisible = false };
            if (!string.IsNullOrEmpty(sub))
            {
                content.Children.Add(new TextBlock
                {
                    Text = sub,
                    FontSize = fnRow ? 7.5 : 8,
                    Foreground = Ui.Solid("#8E96AB"),
                    HorizontalAlignment = HorizontalAlignment.Center,
                    TextLineBounds = TextLineBounds.Tight,
                    Margin = new Thickness(0, 0, 0, fnRow ? 0 : 1),
                });
            }
            if (!string.IsNullOrEmpty(label))
            {
                var tb = new TextBlock
                {
                    Text = label,
                    FontSize = fnRow ? 8 : 10,
                    FontWeight = FontWeights.Bold,
                    Foreground = Ui.Solid("#DDE4F0"),
                    HorizontalAlignment = HorizontalAlignment.Center,
                    TextLineBounds = TextLineBounds.Tight,
                    TextTrimming = TextTrimming.Clip,
                };
                switch (special)
                {
                    case "wasd": tb.Foreground = Ui.Solid("#FFFFFF"); tb.FontWeight = FontWeights.ExtraBold; tb.FontSize = 11; break;
                    case "omen-key": tb.Foreground = Ui.Solid("#FF0055"); tb.FontSize = 11; break;
                    case "power-key": tb.Foreground = Ui.Solid("#FF5252"); tb.FontSize = 11; break;
                    case "calc-key": tb.FontSize = 10; break;
                    case "arrow-key": tb.Foreground = Ui.Solid("#FFFFFF"); tb.FontWeight = FontWeights.Black; tb.FontSize = 11; break;
                }
                content.Children.Add(tb);
            }
            if (special == "tactile" || label == "W")
            {
                Children.Add(new Rectangle
                {
                    Width = 7,
                    Height = 1.5,
                    RadiusX = 1,
                    RadiusY = 1,
                    Fill = Ui.Solid("#BFFFFFFF"),
                    VerticalAlignment = VerticalAlignment.Bottom,
                    Margin = new Thickness(0, 0, 0, 3.5),
                    IsHitTestVisible = false,
                });
            }
            Children.Add(content);

            _outline.BorderBrush = owner.ZoneBrush(zone);
            Children.Add(_outline);

            PointerEntered += (_, _) => { _hover = true; Refresh(); };
            PointerExited += (_, _) => { _hover = false; Refresh(); };
            Tapped += OnTapped;
        }

        public void SetSelected(bool on) => _outline.Visibility = on ? Visibility.Visible : Visibility.Collapsed;

        public void SetPressed(bool down)
        {
            _pressed = down;
            Refresh();
        }

        private async void OnTapped(object sender, TappedRoutedEventArgs e)
        {
            _owner.OnKeyClicked(_zone);
            SetPressed(true);
            await System.Threading.Tasks.Task.Delay(140);
            SetPressed(false);
        }

        private void Refresh()
        {
            _body.Background = _pressed ? BodyPressed : _hover ? BodyHover : _wasd ? BodyWasd : BodyBrush;
            if (!_wasd) _body.BorderBrush = Ui.Solid(_hover ? "#38FFFFFF" : "#14FFFFFF");
            _glow.BorderBrush = _pressed || _hover || _wasd ? _owner.ZoneGlow(_zone) : _owner.ZoneUnder(_zone);
            _glow.Opacity = _pressed ? 0.9 : _hover ? 0.75 : (_wasd ? 0.55 : 0.6);
            _scale.ScaleX = _scale.ScaleY = _pressed ? 0.97 : 1;
            _scale.TranslateY = _pressed ? 2 : 0;
        }
    }
}
