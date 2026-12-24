using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Nodes;
using System.Threading.Tasks;
using Microsoft.UI;
using Microsoft.UI.Text;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Controls.Primitives;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Shapes;
using Nyxcore.Studio.Controls;
using Nyxcore.Studio.Services;

namespace Nyxcore.Studio;

/// <summary>Dialogs: confirm, save profile, settings, effect editor, profile editor (one modal layer, stackable).</summary>
public sealed partial class MainWindow
{
    private sealed record ModalFrame(FrameworkElement Content, double Width, TaskCompletionSource<bool> Result);
    private readonly Stack<ModalFrame> _modals = new();
    private bool _modalWired;

    private Task<bool> ShowModal(FrameworkElement content, double width, Control? focus = null)
    {
        if (!_modalWired)
        {
            _modalWired = true;
            ModalBackdrop.Tapped += (_, _) => CloseModal(false);
        }
        var frame = new ModalFrame(content, width, new TaskCompletionSource<bool>());
        _modals.Push(frame);
        Present(frame);
        if (focus != null) _ui.TryEnqueue(() => focus.Focus(FocusState.Programmatic));
        return frame.Result.Task;
    }

    private void Present(ModalFrame f)
    {
        ModalContent.Content = f.Content;
        ModalCard.Width = Math.Min(f.Width, Math.Max(320, Root.ActualWidth - 32));
        ModalCard.MaxHeight = Math.Max(300, Root.ActualHeight - 40);
        ModalLayer.Visibility = Visibility.Visible;
        ModalScroll.ChangeView(null, 0, null, true);
    }

    private void CloseModal(bool result)
    {
        if (_modals.Count == 0) return;
        var f = _modals.Pop();
        if (_modals.Count > 0) Present(_modals.Peek());
        else
        {
            ModalLayer.Visibility = Visibility.Collapsed;
            ModalContent.Content = null;
        }
        f.Result.TrySetResult(result);
    }

    // ------------------------------------------------------------------ building blocks

    private Grid DialogHead(string title, bool closeButton = true)
    {
        var g = new Grid { Margin = new Thickness(0, 0, 0, 8) };
        g.Children.Add(new TextBlock
        {
            Text = title,
            FontFamily = Ui.Font("NxFontDisplay"),
            FontSize = 17,
            FontWeight = FontWeights.SemiBold,
            Foreground = Ui.Res("NxText"),
            VerticalAlignment = VerticalAlignment.Center,
            TextTrimming = TextTrimming.CharacterEllipsis,
            Margin = new Thickness(0, 0, 40, 0),
        });
        if (closeButton)
        {
            var x = new Button { Style = Ui.Style("NxIconButton"), HorizontalAlignment = HorizontalAlignment.Right };
            x.Content = Icons.Bind("x", 16, x);
            Microsoft.UI.Xaml.Automation.AutomationProperties.SetName(x, "Close");
            x.Click += (_, _) => CloseModal(false);
            g.Children.Add(x);
        }
        return g;
    }

    private static TextBlock DialogText(string text) => new()
    {
        Text = text,
        Foreground = Ui.Res("NxText2"),
        FontSize = 13,
        TextWrapping = TextWrapping.Wrap,
        Margin = new Thickness(0, 0, 0, 2),
    };

    private static TextBlock ErrorText() => new()
    {
        Foreground = Ui.Res("NxDanger"),
        FontSize = 12,
        Margin = new Thickness(0, 8, 0, 0),
        TextWrapping = TextWrapping.Wrap,
        Visibility = Visibility.Collapsed,
    };

    private static void ShowError(TextBlock tb, string text)
    {
        tb.Text = text;
        tb.Visibility = Visibility.Visible;
    }

    private static (Border Field, TextBox Box) TextField(string placeholder, int maxLength)
    {
        var box = new TextBox { PlaceholderText = placeholder, MaxLength = maxLength, FontSize = 14, IsSpellCheckEnabled = false };
        var field = new Border
        {
            Style = Ui.Style("NxField"),
            Height = 38,
            BorderBrush = Ui.Res("NxBorderStrong"),
            Padding = new Thickness(12, 0, 4, 0),
            Child = box,
        };
        Ui.FocusRing(field, box);
        return (field, box);
    }

    private static FrameworkElement FormField(string label, UIElement control, UIElement? extra = null)
    {
        var sp = new StackPanel { Spacing = 7, Margin = new Thickness(0, 14, 0, 0) };
        var head = new Grid();
        head.Children.Add(new TextBlock { Text = label, Style = Ui.Style("NxLabel"), VerticalAlignment = VerticalAlignment.Center });
        if (extra is FrameworkElement fe)
        {
            fe.HorizontalAlignment = HorizontalAlignment.Right;
            head.Children.Add(fe);
        }
        sp.Children.Add(head);
        sp.Children.Add(control);
        return sp;
    }

    private static StackPanel Actions(params Button[] buttons)
    {
        var sp = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 8, HorizontalAlignment = HorizontalAlignment.Right, Margin = new Thickness(0, 18, 0, 0) };
        foreach (var b in buttons) sp.Children.Add(b);
        return sp;
    }

    private Button CancelButton()
    {
        var b = new Button { Style = Ui.Style("NxGhost"), Content = "Cancel" };
        b.Click += (_, _) => CloseModal(false);
        return b;
    }

    private static (StackPanel Panel, NxSlider Slider) SliderField(string label, double min, double max, double step, double value, Func<double, string> fmt)
    {
        var sp = new StackPanel { Spacing = 4 };
        var head = new Grid();
        head.Children.Add(new TextBlock { Text = label, Style = Ui.Style("NxLabel") });
        var val = new TextBlock { Text = fmt(value), Style = Ui.Style("NxMonoValue"), HorizontalAlignment = HorizontalAlignment.Right };
        head.Children.Add(val);
        sp.Children.Add(head);
        var s = new NxSlider { Minimum = min, Maximum = max, Step = step, LargeStep = step * 5 };
        s.Value = value;
        s.ValueChanged += v => val.Text = fmt(v);
        sp.Children.Add(s);
        return (sp, s);
    }

    /// <summary>A colour well (like an &lt;input type=color&gt;): click it to pick with the WinUI colour picker.</summary>
    private sealed class ColorWell : Button
    {
        private readonly Border _swatch = new() { CornerRadius = new CornerRadius(8) };
        public int[] Rgb { get; private set; }

        public ColorWell(int[] rgb, double width, double height)
        {
            Rgb = (int[])rgb.Clone();
            Style = Ui.Style("NxPlain");
            Width = width;
            Height = height;
            Padding = new Thickness(3);
            CornerRadius = new CornerRadius(12);
            Background = Ui.Res("NxSurface2");
            BorderBrush = Ui.Res("NxBorderStrong");
            HorizontalContentAlignment = HorizontalAlignment.Stretch;
            VerticalContentAlignment = VerticalAlignment.Stretch;
            Content = _swatch;
            Set(rgb);

            var picker = new ColorPicker
            {
                IsAlphaEnabled = false,
                IsMoreButtonVisible = false,
                IsColorSliderVisible = true,
                IsHexInputVisible = true,
                ColorSpectrumShape = ColorSpectrumShape.Ring,
                Color = Ui.Rgb(Rgb),
            };
            picker.ColorChanged += (_, e) => Set(new int[] { e.NewColor.R, e.NewColor.G, e.NewColor.B });
            var flyout = new Flyout { Content = picker, Placement = FlyoutPlacementMode.Bottom };
            flyout.Opening += (_, _) => picker.Color = Ui.Rgb(Rgb);
            Flyout = flyout;
        }

        public void Set(int[] rgb)
        {
            Rgb = (int[])rgb.Clone();
            _swatch.Background = Ui.Solid(Rgb);
            ToolTipService.SetToolTip(this, Ui.ToHex(Rgb));
        }
    }

    // ------------------------------------------------------------------ confirm

    private Task<bool> ConfirmDialog(string title, string text, string okLabel = "OK", bool danger = true)
    {
        var sp = new StackPanel();
        sp.Children.Add(DialogHead(title, false));
        sp.Children.Add(DialogText(text));
        var ok = new Button { Style = Ui.Style(danger ? "NxDangerButton" : "NxPrimary"), Content = okLabel };
        ok.Click += (_, _) => CloseModal(true);
        sp.Children.Add(Actions(CancelButton(), ok));
        return ShowModal(sp, 420, ok);
    }

    // ------------------------------------------------------------------ save current as profile

    private void OpenSaveProfileDialog()
    {
        var sp = new StackPanel();
        sp.Children.Add(DialogHead("Save profile", false));
        sp.Children.Add(DialogText("Saves the current colours, effect, speed and brightness."));
        var (field, box) = TextField("Profile name", 48);
        field.Margin = new Thickness(0, 14, 0, 0);
        box.Text = !string.IsNullOrEmpty(_activeProfile) && !IsBuiltinProfile(_activeProfile) ? _activeProfile : "";
        sp.Children.Add(field);
        var err = ErrorText();
        sp.Children.Add(err);
        var save = new Button { Style = Ui.Style("NxPrimary"), Content = "Save" };
        async Task Submit()
        {
            var name = box.Text.Trim();
            if (name.Length == 0) return;
            var error = await SaveCurrentProfile(name);
            if (error != null) { ShowError(err, error); return; }
            CloseModal(true);
        }
        save.Click += async (_, _) => await Submit();
        box.KeyDown += async (_, e) => { if (e.Key == Windows.System.VirtualKey.Enter) { e.Handled = true; await Submit(); } };
        sp.Children.Add(Actions(CancelButton(), save));
        _ = ShowModal(sp, 420, box);
        box.SelectAll();
    }

    // ------------------------------------------------------------------ settings

    private void OpenSettings()
    {
        var sp = new StackPanel();
        sp.Children.Add(DialogHead("Settings"));

        var row = new Grid { Padding = new Thickness(0, 14, 0, 14), BorderBrush = Ui.Res("NxBorder"), BorderThickness = new Thickness(0, 0, 0, 1), ColumnSpacing = 16 };
        row.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        row.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
        var text = new StackPanel { Spacing = 2 };
        text.Children.Add(new TextBlock { Text = "Start with Windows", FontWeight = FontWeights.SemiBold, FontSize = 13.5, Foreground = Ui.Res("NxText") });
        text.Children.Add(new TextBlock { Text = "Runs quietly in the tray at sign-in and takes control of the keyboard with your last lighting.", FontSize = 12, Foreground = Ui.Res("NxText3"), TextWrapping = TextWrapping.Wrap });
        row.Children.Add(text);
        var toggle = new ToggleSwitch { IsOn = _autostart, OnContent = "", OffContent = "", MinWidth = 0, VerticalAlignment = VerticalAlignment.Center };
        Microsoft.UI.Xaml.Automation.AutomationProperties.SetName(toggle, "Start with Windows");
        Grid.SetColumn(toggle, 1);
        row.Children.Add(toggle);
        sp.Children.Add(row);
        bool syncing = false;
        toggle.Toggled += async (_, _) =>
        {
            if (syncing) return;
            bool want = toggle.IsOn;
            try
            {
                var data = await _api.PostAsync("/api/settings/autostart", new JsonObject { ["enabled"] = want });
                _autostart = data?.Bool("autostart") ?? want;
                syncing = true;
                toggle.IsOn = _autostart;
                syncing = false;
                if (data != null && data.Has("success") && !data.Bool("success")) Toast("Couldn't change the startup setting", "error");
                else Toast(_autostart ? "NYXCORE will start with Windows" : "NYXCORE won't start with Windows");
            }
            catch
            {
                syncing = true;
                toggle.IsOn = !want;
                syncing = false;
                Toast("Couldn't change the startup setting", "error");
            }
        };

        var close = new StackPanel { Spacing = 8, Padding = new Thickness(0, 14, 0, 14), BorderBrush = Ui.Res("NxBorder"), BorderThickness = new Thickness(0, 0, 0, 1) };
        close.Children.Add(new TextBlock { Text = "When I close the window", FontWeight = FontWeights.SemiBold, FontSize = 13.5, Foreground = Ui.Res("NxText"), Margin = new Thickness(0, 0, 0, 4) });
        var tray = new RadioButton { Content = "Keep NYXCORE running in the tray", GroupName = "closeAction", IsChecked = _closeToTray, FontSize = 13, Foreground = Ui.Res("NxText2") };
        var quit = new RadioButton { Content = "Quit NYXCORE", GroupName = "closeAction", IsChecked = !_closeToTray, FontSize = 13, Foreground = Ui.Res("NxText2") };
        async Task SaveClose(bool enabled)
        {
            try
            {
                var data = await _api.PostAsync("/api/settings/close-to-tray", new JsonObject { ["enabled"] = enabled });
                _closeToTray = data?.Bool("close_to_tray", enabled) ?? enabled;
            }
            catch (Exception e) { Log.Error("close-to-tray", e); }
        }
        tray.Checked += async (_, _) => await SaveClose(true);
        quit.Checked += async (_, _) => await SaveClose(false);
        close.Children.Add(tray);
        close.Children.Add(quit);
        sp.Children.Add(close);

        var version = typeof(MainWindow).Assembly.GetName().Version;
        sp.Children.Add(new TextBlock
        {
            Text = $"NYXCORE · native app (WinUI 3) · Studio {version?.ToString(3)}",
            FontSize = 12,
            Foreground = Ui.Res("NxText3"),
            Margin = new Thickness(0, 14, 0, 0),
        });
        _ = ShowModal(sp, 500, toggle);
    }

    // ------------------------------------------------------------------ effect editor

    private const int MaxEffectColors = 6;
    private const int MinEffectColors = 2;

    private void OpenEffectEditor(JsonObject? def)
    {
        string? editing = def?.Str("name");
        var sp = new StackPanel();
        sp.Children.Add(DialogHead(def != null ? $"Edit “{editing}”" : "Create effect"));
        sp.Children.Add(DialogText("Pick a pattern and the colours it moves through."));

        var (nameField, nameBox) = TextField("My effect", 32);
        nameBox.Text = editing ?? "";
        sp.Children.Add(FormField("Name", nameField));

        // Pattern: radio cards, three per row.
        string pattern = def?.Str("pattern", "wave") ?? "wave";
        var patternGrid = new UniformCellPanel { Columns = 3, Spacing = 8, RowHeight = 62 };
        var patternButtons = new List<(string Id, Button B)>();
        void MarkPatterns()
        {
            foreach (var (id, b) in patternButtons)
            {
                b.Background = id == pattern ? Ui.Res("NxAccentSoft") : Ui.Res("NxSurface2");
                b.BorderBrush = id == pattern ? Ui.Res("NxAccent") : Ui.Res("NxBorder");
            }
        }
        foreach (var p in _libPatterns)
        {
            var id = p.Str("id");
            var b = new Button
            {
                Style = Ui.Style("NxPlain"),
                CornerRadius = new CornerRadius(9),
                Padding = new Thickness(11, 9, 11, 9),
                HorizontalAlignment = HorizontalAlignment.Stretch,
                VerticalAlignment = VerticalAlignment.Stretch,
                HorizontalContentAlignment = HorizontalAlignment.Stretch,
                VerticalContentAlignment = VerticalAlignment.Top,
            };
            var t = new StackPanel { Spacing = 3 };
            t.Children.Add(Ui.Text(PatternLabel(id), 13, "NxText", FontWeights.SemiBold));
            t.Children.Add(new TextBlock { Text = p.Str("description"), FontSize = 11.5, Foreground = Ui.Res("NxText3"), TextWrapping = TextWrapping.Wrap, MaxLines = 2, TextTrimming = TextTrimming.CharacterEllipsis, LineHeight = 15 });
            b.Content = t;
            b.Click += (_, _) => { pattern = id; MarkPatterns(); };
            patternButtons.Add((id, b));
            patternGrid.Children.Add(b);
        }
        MarkPatterns();
        sp.Children.Add(FormField("Pattern", patternGrid));

        // Colours: 2 to 6 wells, with remove badges and an add button.
        var colors = (def != null ? def.Colors("colors") : _zoneColors.Take(3).Select(c => (int[])c.Clone()).ToList());
        var colorRow = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 10 };
        var wells = new List<ColorWell>();
        void RenderColors()
        {
            colorRow.Children.Clear();
            wells.Clear();
            for (int i = 0; i < colors.Count; i++)
            {
                int index = i;
                var well = new ColorWell(colors[i], 46, 46);
                wells.Add(well);
                var item = new Grid();
                item.Children.Add(well);
                if (colors.Count > MinEffectColors)
                {
                    var rm = new Button
                    {
                        Style = Ui.Style("NxPlain"),
                        Width = 19,
                        Height = 19,
                        Padding = new Thickness(0),
                        CornerRadius = new CornerRadius(10),
                        Background = Ui.Res("NxSurface3"),
                        BorderBrush = Ui.Res("NxBorderStrong"),
                        Foreground = Ui.Res("NxText2"),
                        HorizontalAlignment = HorizontalAlignment.Right,
                        VerticalAlignment = VerticalAlignment.Top,
                        Margin = new Thickness(0, -6, -6, 0),
                    };
                    rm.Content = Icons.Bind("x", 11, rm);
                    Microsoft.UI.Xaml.Automation.AutomationProperties.SetName(rm, $"Remove colour {i + 1}");
                    rm.Click += (_, _) =>
                    {
                        colors = wells.Select(w => w.Rgb).ToList();
                        colors.RemoveAt(index);
                        RenderColors();
                    };
                    item.Children.Add(rm);
                }
                colorRow.Children.Add(item);
            }
            if (colors.Count < MaxEffectColors)
            {
                var add = new Button { Style = Ui.Style("NxPlain"), Width = 46, Height = 46, Padding = new Thickness(0), CornerRadius = new CornerRadius(12), Foreground = Ui.Res("NxText2"), BorderThickness = new Thickness(0) };
                var g = new Grid();
                g.Children.Add(new Rectangle { RadiusX = 12, RadiusY = 12, Stroke = Ui.Res("NxBorderStrong"), StrokeThickness = 1, StrokeDashArray = new DoubleCollection { 3, 2 } });
                var plus = Icons.Bind("plus", 16, add);
                plus.HorizontalAlignment = HorizontalAlignment.Center;
                plus.VerticalAlignment = VerticalAlignment.Center;
                g.Children.Add(plus);
                add.Content = g;
                add.HorizontalContentAlignment = HorizontalAlignment.Stretch;
                add.VerticalContentAlignment = VerticalAlignment.Stretch;
                ToolTipService.SetToolTip(add, "Add a colour");
                add.PointerEntered += (_, _) => add.Foreground = Ui.Res("NxAccent");
                add.PointerExited += (_, _) => add.Foreground = Ui.Res("NxText2");
                add.Click += (_, _) =>
                {
                    colors = wells.Select(w => w.Rgb).ToList();
                    colors.Add(Ui.HsvToRgb(_rng.NextDouble() * 360, 1, 1));
                    RenderColors();
                };
                colorRow.Children.Add(add);
            }
        }
        RenderColors();
        sp.Children.Add(FormField("Colours  (2 to 6)", colorRow));

        var (speedPanel, speed) = SliderField("Speed", 0.2, 3.0, 0.1, def?.Num("speed", 1) ?? 1.0, v => $"{v:0.0}x");
        speedPanel.Margin = new Thickness(0, 14, 0, 0);
        sp.Children.Add(speedPanel);

        var err = ErrorText();
        sp.Children.Add(err);

        async Task Save(bool apply)
        {
            var name = nameBox.Text.Trim();
            if (name.Length == 0)
            {
                ShowError(err, "Give the effect a name.");
                nameBox.Focus(FocusState.Programmatic);
                return;
            }
            var body = new JsonObject
            {
                ["name"] = name,
                ["pattern"] = pattern,
                ["colors"] = new JsonArray(wells.Select(w => (JsonNode)JsonValue.Create(Ui.ToHex(w.Rgb).ToLowerInvariant())!).ToArray()),
                ["speed"] = speed.Value,
                ["original_name"] = editing ?? "",
            };
            try
            {
                var data = await _api.PostAsync("/api/custom-effect/save", body);
                if (data == null || !data.Bool("success"))
                {
                    ShowError(err, data?.Str("error", "Couldn't save the effect.") ?? "Couldn't save the effect.");
                    return;
                }
                CloseModal(true);
                bool renamedRunning = editing != null && _effect == editing;
                ApplyLibraryPayload(data);
                var savedName = data["effect"]?.Str("name") ?? name;
                if (apply) await ApplyLibEffect(savedName);
                else
                {
                    if (renamedRunning) await FetchStatus();
                    Toast($"Saved “{savedName}”", "success");
                }
            }
            catch (Exception e)
            {
                Log.Error("SaveEffect", e);
                ShowError(err, "Couldn't save the effect.");
            }
        }

        var saveBtn = new Button { Style = Ui.Style("NxSecondary"), Content = "Save" };
        saveBtn.Click += async (_, _) => await Save(false);
        var applyBtn = new Button { Style = Ui.Style("NxPrimary") };
        applyBtn.Content = Ui.IconLabel(applyBtn, "play", "Save and apply");
        applyBtn.Click += async (_, _) => await Save(true);
        sp.Children.Add(Actions(CancelButton(), saveBtn, applyBtn));
        _ = ShowModal(sp, 580, nameBox);
    }

    // ------------------------------------------------------------------ profile editor

    private string UniqueCopyName(string baseName)
    {
        var names = new HashSet<string>(_profilesData.Select(p => p.Str("name").ToLowerInvariant()));
        string Trunc(string s) => s.Length > 48 ? s[..48] : s;
        var name = Trunc($"{baseName} (copy)");
        for (int i = 2; names.Contains(name.ToLowerInvariant()); i++) name = Trunc($"{baseName} (copy {i})");
        return name;
    }

    private async Task OpenProfileEditor(JsonObject? profile, bool isCopy)
    {
        if (!_libLoaded) await LoadLibrary();
        string? editing = profile != null && !isCopy ? profile.Str("name") : null;
        var sp = new StackPanel();
        sp.Children.Add(DialogHead(profile == null ? "Create profile" : isCopy ? $"Copy “{profile.Str("name")}”" : $"Edit “{profile.Str("name")}”"));
        sp.Children.Add(DialogText("A profile saves an effect, four zone colours, speed and brightness."));

        var (nameField, nameBox) = TextField("My profile", 48);
        nameBox.Text = profile == null ? "" : isCopy ? UniqueCopyName(profile.Str("name")) : profile.Str("name");
        sp.Children.Add(FormField("Name", nameField));

        var effectBox = new ComboBox { HorizontalAlignment = HorizontalAlignment.Stretch, Height = 38, CornerRadius = new CornerRadius(9), FontSize = 14 };
        sp.Children.Add(FormField("Effect", effectBox));

        var useCurrent = new Button { Style = Ui.Style("NxGhostSmall"), Content = "Use current lighting" };
        ToolTipService.SetToolTip(useCurrent, "Copy the colours, effect, speed and brightness running now");
        var zoneRow = new UniformCellPanel { Columns = 4, Spacing = 10, RowHeight = 64 };
        var wells = new ColorWell[4];
        for (int z = 0; z < 4; z++)
        {
            var cell = new StackPanel { Spacing = 5 };
            wells[z] = new ColorWell(new[] { 255, 255, 255 }, double.NaN, 42) { HorizontalAlignment = HorizontalAlignment.Stretch };
            cell.Children.Add(wells[z]);
            cell.Children.Add(new TextBlock { Text = ZoneNames[z], FontSize = 12, Foreground = Ui.Res("NxText2"), HorizontalAlignment = HorizontalAlignment.Center });
            zoneRow.Children.Add(cell);
        }
        sp.Children.Add(FormField("Zone colours", zoneRow, useCurrent));

        var two = new Grid { ColumnSpacing = 16, Margin = new Thickness(0, 14, 0, 0) };
        two.ColumnDefinitions.Add(new ColumnDefinition());
        two.ColumnDefinitions.Add(new ColumnDefinition());
        var (speedPanel, speed) = SliderField("Speed", 0.2, 3.0, 0.1, 1.0, v => $"{v:0.0}x");
        var (brightPanel, bright) = SliderField("Brightness", 0, 1, 0.01, 1.0, v => $"{Math.Round(v * 100)}%");
        two.Children.Add(speedPanel);
        Grid.SetColumn(brightPanel, 1);
        two.Children.Add(brightPanel);
        sp.Children.Add(two);

        var err = ErrorText();
        sp.Children.Add(err);

        void FillEffects(string selected)
        {
            // Exclusive effects belong to their own profile only.
            if (_exclusiveEffects.Contains(selected)) selected = "Static";
            effectBox.Items.Clear();
            object? pick = null;
            void Group(string label, IEnumerable<string> names)
            {
                var list = names.ToList();
                if (list.Count == 0) return;
                effectBox.Items.Add(new ComboBoxItem { Content = label, IsEnabled = false, FontSize = 12, FontWeight = FontWeights.Bold, Foreground = Ui.Res("NxText3") });
                foreach (var n in list)
                {
                    var item = new ComboBoxItem { Content = n, Tag = n, Padding = new Thickness(22, 6, 12, 6) };
                    effectBox.Items.Add(item);
                    if (n == selected) pick = item;
                }
            }
            Group("Effects", _libEffects.Select(e => e.Str("name")));
            Group("Your effects", _libCustomEffects.Select(e => e.Str("name")));
            if (pick == null && !string.IsNullOrEmpty(selected))
            {
                var item = new ComboBoxItem { Content = selected, Tag = selected };
                effectBox.Items.Insert(0, item);
                pick = item;
            }
            effectBox.SelectedItem = pick;
        }

        void SetValues(string effect, List<int[]> zoneColors, double sp_, double br)
        {
            FillEffects(effect);
            for (int z = 0; z < 4; z++) wells[z].Set(z < zoneColors.Count ? zoneColors[z] : new[] { 255, 255, 255 });
            speed.Value = sp_;
            bright.Value = br;
            // Refresh the value labels too.
            ((TextBlock)((Grid)speedPanel.Children[0]).Children[1]).Text = $"{sp_:0.0}x";
            ((TextBlock)((Grid)brightPanel.Children[0]).Children[1]).Text = $"{Math.Round(br * 100)}%";
        }

        void SetCurrent() => SetValues(_effect, _zoneColors.Select(c => (int[])c.Clone()).ToList(), _speed, _brightness);
        if (profile != null) SetValues(profile.Str("effect", "Static"), profile.Colors("zone_colors"), profile.Num("speed", 1), profile.Num("brightness", 1));
        else SetCurrent();
        useCurrent.Click += (_, _) => SetCurrent();

        async Task Save(bool apply)
        {
            var name = nameBox.Text.Trim();
            if (name.Length == 0)
            {
                ShowError(err, "Give the profile a name.");
                nameBox.Focus(FocusState.Programmatic);
                return;
            }
            var taken = _profilesData.FirstOrDefault(p => string.Equals(p.Str("name"), name, StringComparison.OrdinalIgnoreCase) && p.Str("name") != editing);
            if (taken != null)
            {
                if (taken.Bool("builtin"))
                {
                    ShowError(err, $"“{taken.Str("name")}” is a built-in profile. Pick another name.");
                    return;
                }
                bool ok = await ConfirmDialog($"Replace “{taken.Str("name")}”?", "You already have a profile with this name. Saving replaces it.", "Replace");
                if (!ok) return;
            }
            var effect = (effectBox.SelectedItem as ComboBoxItem)?.Tag as string ?? "Static";
            var body = new JsonObject
            {
                ["name"] = name,
                ["original_name"] = editing ?? "",
                ["effect"] = effect,
                ["zone_colors"] = Json.ColorsNode(wells.Select(w => w.Rgb)),
                ["speed"] = speed.Value,
                ["brightness"] = bright.Value,
            };
            try
            {
                var data = await _api.PostAsync("/api/profile/save", body);
                if (data == null || !data.Bool("success"))
                {
                    ShowError(err, data?.Str("error", "Couldn't save the profile.") ?? "Couldn't save the profile.");
                    return;
                }
                CloseModal(true);
                if (editing != null && _activeProfile == editing) _activeProfile = name;
                ApplyStudioLists(data);
                if (apply)
                {
                    _activeProfile = name;
                    if (await LoadProfile(name)) Toast($"Saved and loaded “{name}”", "success");
                    else Toast($"Saved “{name}”", "success");
                }
                else Toast($"Saved “{name}”", "success");
            }
            catch (Exception e)
            {
                Log.Error("SaveProfile", e);
                ShowError(err, "Couldn't save the profile.");
            }
        }

        var saveBtn = new Button { Style = Ui.Style("NxSecondary"), Content = "Save" };
        saveBtn.Click += async (_, _) => await Save(false);
        var applyBtn = new Button { Style = Ui.Style("NxPrimary") };
        applyBtn.Content = Ui.IconLabel(applyBtn, "play", "Save and apply");
        applyBtn.Click += async (_, _) => await Save(true);
        sp.Children.Add(Actions(CancelButton(), saveBtn, applyBtn));
        _ = ShowModal(sp, 580, nameBox);
        nameBox.SelectAll();
    }
}
