using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Nodes;
using System.Threading.Tasks;
using Microsoft.UI;
using Microsoft.UI.Text;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Shapes;
using Nyxcore.Studio.Controls;
using Nyxcore.Studio.Services;

namespace Nyxcore.Studio;

/// <summary>Studio tab: zones, keyboard, colour, palettes, effects (recent 14), sliders, profiles (recent 20).</summary>
public sealed partial class MainWindow
{
    private static readonly string[] ZoneNames = { "WASD", "Left", "Middle", "Right" };
    private readonly List<Button> _zonePills = new();
    private readonly List<Ellipse[]> _zoneDots = new();
    private readonly Random _rng = new();

    private static readonly (string Name, int[][] Colors)[] Palettes =
    {
        ("Cyberpunk", new[] { new[] { 255, 0, 110 }, new[] { 0, 240, 255 }, new[] { 255, 220, 0 }, new[] { 140, 0, 255 } }),
        ("Synthwave", new[] { new[] { 255, 40, 120 }, new[] { 180, 0, 255 }, new[] { 0, 180, 255 }, new[] { 255, 140, 0 } }),
        ("Aurora", new[] { new[] { 0, 255, 140 }, new[] { 0, 230, 255 }, new[] { 140, 0, 255 }, new[] { 0, 255, 180 } }),
        ("Matrix", new[] { new[] { 0, 255, 70 }, new[] { 0, 230, 40 }, new[] { 0, 255, 90 }, new[] { 0, 200, 30 } }),
        ("Solar Flame", new[] { new[] { 255, 30, 0 }, new[] { 255, 100, 0 }, new[] { 255, 180, 0 }, new[] { 220, 20, 0 } }),
        ("Deep Ice", new[] { new[] { 0, 229, 255 }, new[] { 130, 220, 255 }, new[] { 255, 255, 255 }, new[] { 0, 120, 255 } }),
    };

    private void SetupStudio()
    {
        ZonesTitle.Children.Add(Icons.Make("keyboard", 17, Ui.Res("NxText3")));
        ZonesTitle.Children.Add(new TextBlock { Text = "Zones", Style = (Style)Application.Current.Resources["NxTitle"] });
        EffectsTitle.Children.Add(Icons.Make("layers", 17, Ui.Res("NxText3")));
        EffectsTitle.Children.Add(new TextBlock { Text = "Effects", Style = (Style)Application.Current.Resources["NxTitle"] });
        ColorTitle.Children.Add(Icons.Make("palette", 17, Ui.Res("NxText3")));
        ColorTitle.Children.Add(new TextBlock { Text = "Chroma", Style = (Style)Application.Current.Resources["NxTitle"] });

        ExclusiveBadgeContent.Children.Add(Icons.Make("bolt", 13, Ui.Res("NxGold")));
        ExclusiveBadgeContent.Children.Add(new TextBlock { Text = "", FontSize = 11.5, FontWeight = FontWeights.Bold, Foreground = Ui.Res("NxGold"), VerticalAlignment = VerticalAlignment.Center });
        LibraryBadge.Content = Ui.IconLabel(LibraryBadge, "grid", "Library effect", 13, 6);
        LibraryBadge.Click += (_, _) =>
        {
            _libEffectChip = IsCustomEffect(_effect) ? "Custom" : "All";
            SetView("library");
        };

        EffectSearchIcon.Content = Icons.Make("search", 16, Ui.Res("NxText3"));
        ProfileSearchIcon.Content = Icons.Make("search", 16, Ui.Res("NxText3"));
        Ui.FocusRing(EffectSearchField, EffectSearch);
        Ui.FocusRing(ProfileSearchField, ProfileSearch);
        Ui.FocusRing(HexField, HexInput);

        // Zone pills: All zones (four dots) + one per zone.
        var all = new Button { Style = Ui.Style("NxSegment") };
        var dots = new StackPanel { Orientation = Orientation.Horizontal, Spacing = -3, VerticalAlignment = VerticalAlignment.Center };
        var allDots = new Ellipse[4];
        for (int z = 0; z < 4; z++)
        {
            allDots[z] = new Ellipse { Width = 10, Height = 10, Stroke = Ui.Res("NxSurface"), StrokeThickness = 1.5 };
            dots.Children.Add(allDots[z]);
        }
        var allContent = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 7 };
        allContent.Children.Add(dots);
        allContent.Children.Add(new TextBlock { Text = "All zones", VerticalAlignment = VerticalAlignment.Center });
        all.Content = allContent;
        all.Click += (_, _) => SelectAllZones();
        _zonePills.Add(all);
        ZonePills.Children.Add(all);
        string[] tips = { "Zone 1: W A S D", "Zone 2: left side", "Zone 3: middle", "Zone 4: right side and navigation keys" };
        var zoneDot = new Ellipse[4];
        for (int z = 0; z < 4; z++)
        {
            int zone = z;
            var b = new Button { Style = Ui.Style("NxSegment") };
            ToolTipService.SetToolTip(b, tips[z]);
            var sp = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 7 };
            zoneDot[z] = new Ellipse { Width = 10, Height = 10, Stroke = Ui.Solid("#26FFFFFF"), StrokeThickness = 1.5, VerticalAlignment = VerticalAlignment.Center };
            sp.Children.Add(zoneDot[z]);
            sp.Children.Add(new TextBlock { Text = ZoneNames[z], VerticalAlignment = VerticalAlignment.Center });
            b.Content = sp;
            b.Click += (_, _) => SelectSingleZone(zone);
            _zonePills.Add(b);
            ZonePills.Children.Add(b);
        }
        _zoneDots.Add(allDots);
        _zoneDots.Add(zoneDot);

        Keyboard.ZoneClicked += zone =>
        {
            SelectSingleZone(zone);
            _api.Post("/api/reactive/trigger", new JsonObject { ["zone"] = zone });
        };

        // Sliders
        SliderSpeed.Value = 1;
        SliderBrightness.Value = 1;
        SliderShade.Value = 1;
        SliderSpeed.ValueChanged += v =>
        {
            _speed = v;
            ValSpeed.Text = $"{v:0.0}x";
            PostEffectUpdateThrottled(new JsonObject { ["speed"] = v });
        };
        SliderBrightness.ValueChanged += v =>
        {
            _brightness = v;
            ValBrightness.Text = $"{Math.Round(v * 100)}%";
            PostEffectUpdateThrottled(new JsonObject { ["brightness"] = v });
        };
        SliderShade.ValueChanged += v =>
        {
            ValShade.Text = $"{Math.Round(v * 100)}%";
            Wheel.SetValue(v);
        };

        // Colour
        Wheel.ColorPicked += (r, g, b) =>
        {
            UpdateHexInput(r, g, b);
            ApplyRgbToSelectedZones(r, g, b);
        };
        HexInput.TextChanged += (_, _) =>
        {
            var c = Ui.ParseHex(HexInput.Text);
            if (c != null) HexSwatch.Background = Ui.Solid(c);
        };
        HexInput.KeyDown += (_, e) =>
        {
            if (e.Key == Windows.System.VirtualKey.Enter) { CommitHex(); e.Handled = true; }
        };
        HexInput.LostFocus += (_, _) => CommitHex();

        foreach (var (name, colors) in Palettes)
        {
            var chip = new Button
            {
                Style = Ui.Style("NxPlain"),
                Background = Ui.Res("NxSurface2"),
                BorderBrush = Ui.Res("NxBorder"),
                CornerRadius = new CornerRadius(10),
                Padding = new Thickness(8),
                HorizontalAlignment = HorizontalAlignment.Stretch,
                VerticalAlignment = VerticalAlignment.Stretch,
                HorizontalContentAlignment = HorizontalAlignment.Stretch,
            };
            var sp = new StackPanel { Spacing = 6 };
            sp.Children.Add(new Border { Height = 8, CornerRadius = new CornerRadius(4), Background = Ui.Stripes(colors) });
            sp.Children.Add(Ui.Text(name, 12, "NxText2", FontWeights.SemiBold));
            chip.Content = sp;
            var palette = colors;
            chip.Click += async (_, _) =>
            {
                if (_chromaLocked) { ColorChangeLocked(); return; }
                await ApplyPalette(palette.Select(c => (int[])c.Clone()).ToList());
                ClearActiveProfile();
                Toast($"{name} palette applied");
            };
            PaletteGrid.Children.Add(chip);
        }

        BtnRandomColors.Content = Ui.IconLabel(BtnRandomColors, "dice", "Random colors");
        BtnSurprise.Content = Ui.IconLabel(BtnSurprise, "sparkles", "Surprise me");
        BtnRandomColors.Click += async (_, _) =>
        {
            if (_chromaLocked) { ColorChangeLocked(); return; }
            await ApplyPalette(GenerateHarmonicPalette());
            ClearActiveProfile();
        };
        BtnSurprise.Click += async (_, _) => await RandomizeFull();
        // The card body ignores the pointer while locked; a tap on the card says why.
        ChromaCard.Tapped += (_, _) => ColorChangeLocked();

        BtnSaveProfile.Content = Ui.IconLabel(BtnSaveProfile, "plus", "Save current");
        BtnSaveProfile.Click += (_, _) => OpenSaveProfileDialog();

        EffectSearch.TextChanged += (_, _) =>
        {
            _effectFilter = EffectSearch.Text.Trim().ToLowerInvariant();
            if (_effectFilter.Length > 0 && !_libLoaded) _ = LoadLibrary();
            RenderEffectsList();
        };
        ProfileSearch.TextChanged += (_, _) =>
        {
            _profileFilter = ProfileSearch.Text.Trim().ToLowerInvariant();
            RenderProfilesList();
        };
        ProfilesHost.SizeChanged += (_, _) => FitProfilesGrid();
        EffectsScroll.SizeChanged += (_, _) => FitEffectsDeck();

        UpdateZonePillStyles();
        UpdateZoneSwatches();
        SetView(Settings.Get("view", "studio") == "library" ? "library" : "studio");
    }

    // ================================================================= exclusive lock

    private string ExclusiveLockOwner()
    {
        if (!_exclusiveEffects.Contains(_effect)) return "";
        return _exclusiveOwners.TryGetValue(_effect, out var o) ? o : (!string.IsNullOrEmpty(_activeProfile) ? _activeProfile : _effect);
    }

    private bool EffectChangeLocked(string name)
    {
        var owner = ExclusiveLockOwner();
        if (owner.Length == 0 || name == _effect) return false;
        Toast($"{owner} is an exclusive profile, so its effect is locked. Load another profile to change effects.");
        return true;
    }

    // Exclusive profiles own their colours too: the Chroma card goes inactive while one runs.
    private bool _chromaLocked;

    private bool ColorChangeLocked()
    {
        if (!_chromaLocked) return false;
        var owner = ExclusiveLockOwner();
        Toast($"{(owner.Length > 0 ? owner : "This")} is an exclusive profile, so its colours are locked. Load another profile to change colours.");
        return true;
    }

    private void SetChromaLocked(bool locked, string effect)
    {
        var owner = _exclusiveOwners.TryGetValue(effect, out var o) ? o : effect;
        ToolTipService.SetToolTip(ChromaCard, locked ? $"{owner} uses its own colours. Load another profile to change colours." : null);
        if (locked == _chromaLocked) return;
        _chromaLocked = locked;
        ChromaBody.Opacity = locked ? 0.42 : 1;
        ChromaBody.IsHitTestVisible = !locked;
        Wheel.IsTabStop = !locked;
        HexInput.IsTabStop = !locked;
        HexInput.IsReadOnly = locked;
        SliderShade.Locked = locked;
        BtnRandomColors.IsTabStop = !locked;
        BtnSurprise.IsTabStop = !locked;
        foreach (var chip in PaletteGrid.Children.OfType<Control>()) chip.IsTabStop = !locked;
    }

    // ================================================================= zones & colour

    private void SelectAllZones()
    {
        _selectedZones = new HashSet<int> { 0, 1, 2, 3 };
        Keyboard.SetSelectedZones(_selectedZones);
        UpdateZonePillStyles();
    }

    private void SelectSingleZone(int z)
    {
        _selectedZones = new HashSet<int> { z };
        Keyboard.SetSelectedZones(_selectedZones);
        UpdateZonePillStyles();
        var c = _zoneColors[z];
        Wheel.SetColor(c[0], c[1], c[2]);
        UpdateHexInput(c[0], c[1], c[2]);
    }

    private void UpdateZonePillStyles()
    {
        for (int i = 0; i < _zonePills.Count; i++)
        {
            bool on = i == 0 ? _selectedZones.Count == 4 : _selectedZones.Count == 1 && _selectedZones.Contains(i - 1);
            SetSegment(_zonePills[i], on);
        }
        foreach (var d in _zoneDots[0]) d.Stroke = _selectedZones.Count == 4 ? Ui.Res("NxSurface3") : Ui.Res("NxSurface");
        ColorTarget.Text = _selectedZones.Count == 4 ? "Editing all zones" : $"Editing {ZoneNames[_selectedZones.First()]} zone";
    }

    private void UpdateZoneSwatches()
    {
        for (int z = 0; z < 4; z++)
        {
            var brush = Ui.Solid(_zoneColors[z]);
            _zoneDots[0][z].Fill = brush;
            _zoneDots[1][z].Fill = brush;
        }
    }

    private void UpdateHexInput(int r, int g, int b)
    {
        var hex = Ui.ToHex(new[] { r, g, b });
        if (HexInput.FocusState == FocusState.Unfocused) HexInput.Text = hex;
        ValRgb.Text = $"RGB {r}, {g}, {b}";
        HexSwatch.Background = Ui.Solid(new[] { r, g, b });
        SliderShade.Value = Wheel.Value;
        ValShade.Text = $"{Math.Round(Wheel.Value * 100)}%";
        var hue = Ui.HsvToRgb(Wheel.Hue, Wheel.Saturation, 1);
        SliderShade.TrackBrush = Ui.Gradient(new List<int[]> { new[] { 0, 0, 0 }, hue });
    }

    private string _lastCommittedHex = "";

    private void CommitHex()
    {
        if (_chromaLocked) return;
        var c = Ui.ParseHex(HexInput.Text);
        if (c == null)
        {
            Toast("Enter a colour like #FF0055", "error");
            return;
        }
        var hex = Ui.ToHex(c);
        if (hex == _lastCommittedHex && hex == Ui.ToHex(Wheel.Rgb)) return;
        _lastCommittedHex = hex;
        Wheel.SetColor(c[0], c[1], c[2]);
        HexInput.Text = hex;
        UpdateHexInput(c[0], c[1], c[2]);
        ApplyRgbToSelectedZones(c[0], c[1], c[2]);
    }

    // Colour writes are coalesced: while one request is in flight only the newest colour is kept.
    private (int[] Zones, int[] Rgb)? _pendingColor;
    private bool _colorInFlight;

    private void ApplyRgbToSelectedZones(int r, int g, int b)
    {
        if (ColorChangeLocked()) return;
        foreach (var z in _selectedZones) _zoneColors[z] = new[] { r, g, b };
        UpdateZoneSwatches();
        Keyboard.UpdateLighting(_zoneColors);
        _pendingColor = (_selectedZones.ToArray(), new[] { r, g, b });
        ClearActiveProfile();
        _ = FlushColorWrites();
    }

    private async Task FlushColorWrites()
    {
        if (_colorInFlight || _pendingColor == null) return;
        _colorInFlight = true;
        var job = _pendingColor.Value;
        _pendingColor = null;
        try
        {
            if (job.Zones.Length == 4)
            {
                await _api.PostAsync("/api/color/all", new JsonObject { ["colors"] = Json.ColorsNode(_zoneColors) });
            }
            else
            {
                foreach (var z in job.Zones)
                    await _api.PostAsync("/api/color/zone", new JsonObject { ["zone"] = z, ["r"] = job.Rgb[0], ["g"] = job.Rgb[1], ["b"] = job.Rgb[2] });
            }
            UpdateHandoverDisplay("NYXCORE", true);
        }
        catch (Exception e) { Log.Error("Colour update", e); }
        finally
        {
            _colorInFlight = false;
            if (_pendingColor != null) _ = FlushColorWrites();
        }
    }

    private async Task ApplyPalette(List<int[]> palette)
    {
        if (palette.Count < 4 || ColorChangeLocked()) return;
        _zoneColors = palette;
        UpdateZoneSwatches();
        Keyboard.UpdateLighting(_zoneColors);
        var first = _zoneColors[_selectedZones.Count == 1 ? _selectedZones.First() : 0];
        Wheel.SetColor(first[0], first[1], first[2]);
        UpdateHexInput(first[0], first[1], first[2]);
        try
        {
            await _api.PostAsync("/api/color/all", new JsonObject { ["colors"] = Json.ColorsNode(_zoneColors) });
        }
        catch (Exception e) { Log.Error("ApplyPalette", e); }
        UpdateHandoverDisplay("NYXCORE", true);
    }

    private List<int[]> GenerateHarmonicPalette()
    {
        double baseH = _rng.NextDouble() * 360;
        int mode = _rng.Next(5);
        double roll = _rng.NextDouble();
        string style = roll < 0.35 ? "pastel" : roll < 0.60 ? "radiant_tint" : roll < 0.75 ? "zone_accent" : "vivid";
        var palette = new List<int[]>();
        for (int i = 0; i < 4; i++)
        {
            double h = mode switch
            {
                0 => (baseH + i * 35) % 360,
                1 => (baseH + (i % 3) * 120) % 360,
                2 => (baseH + (i % 2 == 0 ? 0 : 180) + (i >= 2 ? 30 : 0)) % 360,
                3 => (baseH + i * 90) % 360,
                _ => (baseH + (i == 0 ? 0 : i == 1 ? 150 : i == 2 ? 210 : 35)) % 360,
            };
            double s, v;
            switch (style)
            {
                case "pastel": s = 0.20 + _rng.NextDouble() * 0.28; v = 0.95 + _rng.NextDouble() * 0.05; break;
                case "radiant_tint": s = 0.40 + _rng.NextDouble() * 0.25; v = 0.92 + _rng.NextDouble() * 0.08; break;
                case "zone_accent":
                    if (i == 0) { s = 0.85 + _rng.NextDouble() * 0.15; v = 0.95 + _rng.NextDouble() * 0.05; }
                    else { s = 0.22 + _rng.NextDouble() * 0.28; v = 0.94 + _rng.NextDouble() * 0.06; }
                    break;
                default: s = 0.80 + _rng.NextDouble() * 0.20; v = 0.90 + _rng.NextDouble() * 0.10; break;
            }
            palette.Add(Ui.HsvToRgb(h, s, v));
        }
        return palette;
    }

    private async Task RandomizeFull()
    {
        if (EffectChangeLocked("")) return;
        // Pick from the whole Library: load it first if the Library view hasn't been opened yet.
        if (!_libLoaded) await LoadLibrary();

        // About 1 in 3: load a whole profile. Exclusive ones are skipped: they lock effects, so the next press would be refused.
        var profiles = _profilesData.Where(p => p.Str("name").Length > 0 && p.Str("name") != _activeProfile
            && !p.Bool("exclusive") && !_exclusiveEffects.Contains(p.Str("effect"))).ToList();
        if (profiles.Count > 0 && _rng.Next(3) == 0)
        {
            var name = profiles[_rng.Next(profiles.Count)].Str("name");
            bool loaded = await LoadProfile(name);
            if (loaded && _activeProfile == name)
            {
                Toast($"Surprise: {name}");
                return;
            }
            if (_profileLoading) return;  // another load is running and will win
        }

        // Otherwise a random effect from the whole list, minus still, dark-until-a-key and exclusive effects.
        var blocked = new HashSet<string>(new[] { "Static", "Stealth", "Off" }.Concat(_exclusiveEffects).Concat(_eventDrivenEffects));
        var pool = AllEffectNames().Where(e => !blocked.Contains(e)).Distinct().ToList();
        if (pool.Count == 0)
            pool = new List<string> { "Breathing", "Color Wave", "Spectrum Cycle", "Prismatic Aurora", "Plasma Pulse", "Cyber Glitch", "Cosmic Starlight", "Solar Flare", "Binary Cascade" };
        if (pool.Count > 1) pool = pool.Where(e => e != _effect).ToList();
        var chosen = pool[_rng.Next(pool.Count)];
        double speed = Math.Round(0.8 + _rng.NextDouble() * 1.5, 1);

        // Colours: a generated harmony, one of the Chroma palette chips, or a random profile's colours.
        var palette = GenerateHarmonicPalette();
        var source = "Random harmony";
        var colorProfiles = _profilesData.Where(p => p.Colors("zone_colors").Count == 4).ToList();
        int roll = _rng.Next(3);
        if (roll == 1 && Palettes.Length > 0)
        {
            var (pname, colors) = Palettes[_rng.Next(Palettes.Length)];
            palette = colors.Select(c => (int[])c.Clone()).ToList();
            source = $"{pname} palette";
        }
        else if (roll == 2 && colorProfiles.Count > 0)
        {
            var p = colorProfiles[_rng.Next(colorProfiles.Count)];
            palette = p.Colors("zone_colors");
            source = $"{p.Str("name")} colours";
        }

        await ApplyPalette(palette);
        _effect = chosen;
        _speed = speed;
        SetSpeedUi(speed);
        MarkActiveEffect(chosen);
        ClearActiveProfile();
        Toast($"{chosen} · {source} · {speed:0.0}x");
        await PostEffectUpdate(new JsonObject { ["effect"] = chosen, ["speed"] = speed });
    }

    private void SetSpeedUi(double v)
    {
        SliderSpeed.Value = v;
        ValSpeed.Text = $"{v:0.0}x";
    }

    private void SetBrightnessUi(double v)
    {
        SliderBrightness.Value = v;
        ValBrightness.Text = $"{Math.Round(v * 100)}%";
    }

    // ================================================================= effects

    private List<string> AllEffectNames()
    {
        if (!_libLoaded) return _effectsList.ToList();
        return _libEffects.Select(e => e.Str("name")).Concat(_libCustomEffects.Select(e => e.Str("name"))).ToList();
    }

    private string EffectSearchText(string name)
    {
        var text = name.ToLowerInvariant();
        if (_libLoaded)
        {
            var info = _libEffects.FirstOrDefault(e => e.Str("name") == name);
            if (info != null) text += " " + (info.Str("category") + " " + info.Str("description")).ToLowerInvariant();
            else if (IsCustomEffect(name)) text += " custom";
        }
        return text;
    }

    private string _deckSignature = "";
    private readonly Dictionary<string, Button> _effectTiles = new();

    private void RenderEffectsList()
    {
        using var perfScope = Perf.Measure("RenderEffectsList");
        var source = _effectFilter.Length > 0
            ? AllEffectNames().Where(n => EffectSearchText(n).Contains(_effectFilter)).ToList()
            : _effectsList;
        var names = source.Where(n => !_exclusiveEffects.Contains(n)).ToList();
        bool searching = names.Count > 14;
        EffectsEmpty.Visibility = _effectFilter.Length > 0 && names.Count == 0 ? Visibility.Visible : Visibility.Collapsed;

        var sig = string.Join("|", names) + (searching ? "#s" : "");
        if (sig != _deckSignature)
        {
            _deckSignature = sig;
            EffectsDeck.Children.Clear();
            _effectTiles.Clear();
            foreach (var n in names)
            {
                var tile = BuildEffectTile(n);
                _effectTiles[n] = tile;
                EffectsDeck.Children.Add(tile);
            }
            _effectsSearching = searching;
            FitEffectsDeck();
        }
        MarkActiveEffect(_effect);
    }

    private bool _effectsSearching;
    private const double MinEffectRow = 66;

    /// <summary>
    /// More than 14 matches, or a window too short for two readable rows of tiles: fixed-height rows
    /// that scroll. Otherwise two rows that fill the card.
    /// </summary>
    private void FitEffectsDeck()
    {
        double h = EffectsScroll.ActualHeight;
        bool crowded = h > 0 && (h - EffectsDeck.Spacing) / 2 < MinEffectRow;
        bool scroll = _effectsSearching || crowded;
        double row = _effectsSearching ? 92 : crowded ? MinEffectRow + 14 : double.NaN;
        if (EffectsDeck.RowHeight.Equals(row) && EffectsScroll.VerticalScrollMode == (scroll ? ScrollMode.Enabled : ScrollMode.Disabled)) return;
        EffectsDeck.RowHeight = row;
        EffectsScroll.VerticalScrollMode = scroll ? ScrollMode.Enabled : ScrollMode.Disabled;
        EffectsScroll.VerticalScrollBarVisibility = scroll ? ScrollBarVisibility.Auto : ScrollBarVisibility.Disabled;
        EffectsDeck.InvalidateMeasure();
    }

    private Button BuildEffectTile(string name)
    {
        var tile = new Button
        {
            Style = Ui.Style("NxPlain"),
            Background = Ui.Res("NxSurface2"),
            BorderBrush = Ui.Res("NxBorder"),
            CornerRadius = new CornerRadius(12),
            Padding = new Thickness(4, 6, 4, 6),
            HorizontalAlignment = HorizontalAlignment.Stretch,
            VerticalAlignment = VerticalAlignment.Stretch,
            Tag = name,
        };
        AutomationName(tile, name);
        var sp = new StackPanel { Spacing = 7, HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center };
        var icon = Ui.Emoji(Icons.Effect(name, IsCustomEffect(name)), 24);
        sp.Children.Add(icon);
        sp.Children.Add(new TextBlock
        {
            Text = name,
            FontSize = 12.3,
            FontWeight = FontWeights.SemiBold,
            Foreground = Ui.Res("NxText"),
            TextAlignment = TextAlignment.Center,
            TextWrapping = TextWrapping.Wrap,
            MaxLines = 2,
            TextTrimming = TextTrimming.CharacterEllipsis,
            LineHeight = 14,
            HorizontalAlignment = HorizontalAlignment.Center,
        });
        tile.Content = sp;
        tile.PointerEntered += (_, _) => { if (!_exclusiveEffects.Contains(_effect) || name == _effect) icon.RenderTransform = new ScaleTransform { ScaleX = 1.12, ScaleY = 1.12, CenterX = 12, CenterY = 12 }; };
        tile.PointerExited += (_, _) => icon.RenderTransform = null;
        tile.Click += async (_, _) =>
        {
            if (_exclusiveEffects.Contains(name) || EffectChangeLocked(name)) return;
            // Keep the loaded profile (and its colours): only the effect changes.
            _effect = name;
            MarkActiveEffect(name);
            RenderProfilesList();
            await PostEffectUpdate(new JsonObject { ["effect"] = name });
        };
        return tile;
    }

    private static void AutomationName(UIElement el, string name) =>
        Microsoft.UI.Xaml.Automation.AutomationProperties.SetName(el, name);

    private void MarkActiveEffect(string name)
    {
        using var perfScope = Perf.Measure("MarkActiveEffect");
        bool any = false;
        bool locked = _exclusiveEffects.Contains(name);
        foreach (var (n, tile) in _effectTiles)
        {
            bool on = n == name;
            any |= on;
            tile.Background = on ? Ui.Res("NxAccentSoft") : Ui.Res("NxSurface2");
            tile.BorderBrush = on ? Ui.Res("NxAccent") : Ui.Res("NxBorder");
            tile.Opacity = locked && !on ? 0.42 : 1;
        }
        ExclusiveBadge.Visibility = locked ? Visibility.Visible : Visibility.Collapsed;
        if (locked && ExclusiveBadgeContent.Children[1] is TextBlock tb) tb.Text = $"{name} (exclusive)";
        bool inRecent = _effectsList.Contains(name);
        LibraryBadge.Visibility = any || inRecent || locked || string.IsNullOrEmpty(name) || _effectTiles.Count == 0
            ? Visibility.Collapsed : Visibility.Visible;
        if (LibraryBadge.Content is StackPanel lsp && lsp.Children.Count > 1 && lsp.Children[1] is TextBlock lt)
        {
            lt.Text = name;
            lt.TextTrimming = TextTrimming.CharacterEllipsis;
        }
        SetChromaLocked(locked, name);
        LibraryRefresh();
    }

    // Slider drags: at most ~30 requests a second and never more than one in flight; the newest values win.
    private JsonObject? _pendingEffectParams;
    private bool _effectQueued, _effectInFlight;

    private void PostEffectUpdateThrottled(JsonObject p)
    {
        _pendingEffectParams ??= new JsonObject();
        foreach (var kv in p.ToList()) _pendingEffectParams[kv.Key] = kv.Value?.DeepClone();
        if (_effectQueued || _effectInFlight) return;
        _effectQueued = true;
        RunLater(33, () => _ = FlushEffectParams());
    }

    private async Task FlushEffectParams()
    {
        _effectQueued = false;
        var send = _pendingEffectParams;
        _pendingEffectParams = null;
        if (send == null) return;
        _effectInFlight = true;
        try { await PostEffectUpdate(send); }
        finally
        {
            _effectInFlight = false;
            if (_pendingEffectParams != null && !_effectQueued)
            {
                _effectQueued = true;
                RunLater(33, () => _ = FlushEffectParams());
            }
        }
    }

    private async Task PostEffectUpdate(JsonObject p)
    {
        try
        {
            bool hasEffect = p.ContainsKey("effect");
            var data = await _api.PostAsync("/api/effect", p);
            UpdateHandoverDisplay("NYXCORE", true);
            if (!hasEffect || data == null) return;
            if (data.Bool("locked"))
            {
                // The engine refused: an exclusive profile is running. Show what is really running.
                Toast(data.Str("error"));
                _effect = data.Str("effect", _effect);
                MarkActiveEffect(_effect);
                RenderProfilesList();
                return;
            }
            ApplyStudioLists(data);
        }
        catch (Exception e) { Log.Error("Effect update", e); }
    }

    /// <summary>Take the Studio lists (recent effects and profiles) from any API answer that carries them.</summary>
    private void ApplyStudioLists(JsonObject? data)
    {
        if (data == null) return;
        bool changed = false;
        var effects = data.Strings("effects_list");
        if (data.Has("effects_list") && string.Join("|", effects) != string.Join("|", _effectsList))
        {
            _effectsList = effects;
            RenderEffectsList();
        }
        var studio = data.Strings("studio_profiles");
        if (data.Has("studio_profiles") && string.Join("|", studio) != string.Join("|", _studioProfiles))
        {
            _studioProfiles = studio;
            changed = true;
        }
        var pd = data.Objects("profiles_data");
        if (pd.Count > 0) _profilesData = pd;
        if (changed || data.Has("profiles_data")) RenderProfilesList();
    }

    // ================================================================= profiles

    private bool IsBuiltinProfile(string name) => _profilesData.FirstOrDefault(p => p.Str("name") == name)?.Bool("builtin") == true;

    /// <summary>The loaded profile, and whether its effect has been swapped since it was loaded.</summary>
    private (JsonObject Profile, bool Edited)? ActiveProfileState()
    {
        if (string.IsNullOrEmpty(_activeProfile)) return null;
        var p = _profilesData.FirstOrDefault(x => x.Str("name") == _activeProfile);
        if (p == null) return null;
        // While a profile is loading, its effect and _effect can briefly disagree (the answer and
        // the live stream land separately): don't flash the "effect changed" look in between.
        return (p, !_profileLoading && p.Str("effect") != _effect);
    }

    private void ClearActiveProfile()
    {
        if (string.IsNullOrEmpty(_activeProfile)) return;
        _activeProfile = "";
        RenderProfilesList();
    }

    private List<JsonObject> StudioProfiles()
    {
        if (_studioProfiles.Count == 0) return _profilesData.Where(p => p.Str("collection") != "library").ToList();
        var byName = new Dictionary<string, JsonObject>(StringComparer.OrdinalIgnoreCase);
        foreach (var p in _profilesData) byName[p.Str("name")] = p;
        return _studioProfiles.Select(n => byName.TryGetValue(n, out var p) ? p : null).Where(p => p != null).Cast<JsonObject>().ToList();
    }

    private readonly Dictionary<string, FrameworkElement> _profileCards = new();

    private void RenderProfilesListNow()
    {
        using var perfScope = Perf.Measure("RenderProfilesList");
        var recent = StudioProfiles();
        ProfilesCount.Text = recent.Count.ToString();
        var list = _profileFilter.Length > 0 ? _profilesData : recent;
        var visible = list.Where(p =>
            _profileFilter.Length == 0 ||
            p.Str("name").ToLowerInvariant().Contains(_profileFilter) ||
            p.Str("effect").ToLowerInvariant().Contains(_profileFilter)).ToList();
        ProfilesEmpty.Visibility = visible.Count > 0 ? Visibility.Collapsed : Visibility.Visible;

        var items = visible.Select(p =>
        {
            var name = p.Str("name");
            bool active = name == _activeProfile;
            // Everything the card shows: rebuilt only when one of these changes.
            var key = $"{p.ToJsonString()}|{active}|{(active ? _effect : "")}|{_exclusiveEffects.Contains(p.Str("effect"))}";
            return (key, (Func<FrameworkElement>)(() => BuildProfileCard(p)));
        }).ToList();
        Reconcile(ProfilesGrid, _profileCards, items);
        FitProfilesGrid();
    }

    private FrameworkElement BuildProfileCard(JsonObject item)
    {
        var name = item.Str("name");
        var colors = item.Colors("zone_colors");
        while (colors.Count < 4) colors.Add(new[] { 255, 255, 255 });
        var effect = item.Str("effect", "Static");
        bool exclusive = _exclusiveEffects.Contains(effect) || item.Bool("exclusive");
        bool builtin = item.Bool("builtin");
        bool active = name == _activeProfile;

        var host = new Grid();
        var card = new Button
        {
            Style = Ui.Style("NxPlain"),
            CornerRadius = new CornerRadius(9),
            Padding = new Thickness(8, 3, 8, 3),
            HorizontalAlignment = HorizontalAlignment.Stretch,
            VerticalAlignment = VerticalAlignment.Stretch,
            HorizontalContentAlignment = HorizontalAlignment.Stretch,
            VerticalContentAlignment = VerticalAlignment.Stretch,
            Background = active ? (exclusive ? Ui.Solid("#14F5C04A") : Ui.Res("NxAccentSoft")) : Ui.Res("NxSurface2"),
            BorderBrush = active ? (exclusive ? Ui.Res("NxGold") : Ui.Res("NxAccent")) : Ui.Res("NxBorder"),
        };
        string tip = $"{name} · {effect}{(exclusive ? " (exclusive)" : "")}";
        AutomationName(card, name);

        // Fits a 40 px row (the smallest before the grid scrolls) without clipping the effect line.
        var body = new Grid { RowSpacing = 1 };
        body.RowDefinitions.Add(new RowDefinition { Height = new GridLength(1, GridUnitType.Star) });
        body.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
        var top = new Grid { ColumnSpacing = 8, VerticalAlignment = VerticalAlignment.Center };
        top.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(18) });
        top.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        top.Children.Add(Ui.Emoji(Icons.Profile(name), 15));
        var meta = new StackPanel { VerticalAlignment = VerticalAlignment.Center };
        Grid.SetColumn(meta, 1);
        var title = Ui.Text(name, 12, "NxText", FontWeights.SemiBold);
        title.LineHeight = 15;
        title.LineStackingStrategy = LineStackingStrategy.BlockLineHeight;
        meta.Children.Add(title);
        var tag = new TextBlock { FontSize = 11, FontWeight = FontWeights.SemiBold, Foreground = Ui.Res("NxAccent"), TextTrimming = TextTrimming.CharacterEllipsis, TextWrapping = TextWrapping.NoWrap, LineHeight = 14, LineStackingStrategy = LineStackingStrategy.BlockLineHeight };
        if (exclusive)
        {
            tag.Foreground = Ui.Res("NxGold");
            tag.Text = $"{Icons.Effect(effect)} {effect}";
        }
        else
        {
            var st = active ? ActiveProfileState() : null;
            if (st is { Edited: true })
            {
                tag.Text = $"{_effect} · edited";
                tag.FontStyle = Windows.UI.Text.FontStyle.Italic;
                tip = $"{name} · effect swapped to {_effect} (was {effect})";
            }
            else tag.Text = effect;
        }
        if (!builtin)
            tag.Inlines.Add(new Microsoft.UI.Xaml.Documents.Run { Text = " · Custom", Foreground = Ui.Res("NxViolet") });
        meta.Children.Add(tag);
        top.Children.Add(meta);
        // The card already shows the name and effect: a tooltip only helps when one of them is cut off.
        // It opens below the card so it never covers the card's own title.
        void UpdateTip()
        {
            bool cut = title.IsTextTrimmed || tag.IsTextTrimmed;
            ToolTipService.SetToolTip(card, cut ? new ToolTip { Content = tip, Placement = Microsoft.UI.Xaml.Controls.Primitives.PlacementMode.Bottom } : null);
        }
        title.IsTextTrimmedChanged += (_, _) => UpdateTip();
        tag.IsTextTrimmedChanged += (_, _) => UpdateTip();
        body.Children.Add(top);
        var bar = new Border { Height = 3, CornerRadius = new CornerRadius(2), Opacity = active ? 1 : 0.85 };
        var g = new LinearGradientBrush { StartPoint = new Windows.Foundation.Point(0, 0.5), EndPoint = new Windows.Foundation.Point(1, 0.5) };
        double[] offs = { 0, 0.33, 0.66, 1 };
        for (int i = 0; i < 4; i++) g.GradientStops.Add(new GradientStop { Color = Ui.Rgb(colors[i]), Offset = offs[i] });
        bar.Background = g;
        Grid.SetRow(bar, 1);
        body.Children.Add(bar);
        card.Content = body;

        card.Click += async (_, _) =>
        {
            _activeProfile = name;
            RenderProfilesList();
            await LoadProfile(name);
        };
        host.Children.Add(card);

        if (!builtin)
        {
            var del = new Button
            {
                Style = Ui.Style("NxIconButton"),
                Width = 24,
                Height = 24,
                Background = Ui.Res("NxSurface3"),
                HorizontalAlignment = HorizontalAlignment.Right,
                VerticalAlignment = VerticalAlignment.Top,
                Margin = new Thickness(0, 4, 4, 0),
                Opacity = 0,
            };
            del.Content = Icons.Bind("trash", 14, del);
            ToolTipService.SetToolTip(del, "Delete profile");
            AutomationName(del, $"Delete profile {name}");
            del.Click += async (_, _) => await RequestDeleteProfile(name);
            del.PointerEntered += (_, _) => del.Foreground = Ui.Res("NxDanger");
            del.PointerExited += (_, _) => del.Foreground = Ui.Res("NxText2");
            host.PointerEntered += (_, _) => del.Opacity = 1;
            host.PointerExited += (_, _) => del.Opacity = 0;
            del.GotFocus += (_, _) => del.Opacity = 1;
            card.RightTapped += async (_, e) => { e.Handled = true; await RequestDeleteProfile(name); };
            host.Children.Add(del);
        }
        return host;
    }

    private const double MinProfileRow = 40;

    /// <summary>Size the profile grid so every profile is visible at once (no scrolling).</summary>
    private void FitProfilesGrid()
    {
        double width = ProfilesHost.ActualWidth, height = ProfilesHost.ActualHeight;
        if (width <= 0) return;
        int n = Math.Max(ProfilesGrid.Children.Count, StudioProfiles().Count);
        int cols = Math.Max(2, (int)Math.Floor((width + 6) / (138 + 6)));
        int rows = Math.Max(1, (int)Math.Ceiling(n / (double)cols));
        while (rows > 1 && (height - (rows - 1) * 6) / rows < MinProfileRow && (width + 6) / (cols + 1) - 6 >= 118)
        {
            cols++;
            rows = (int)Math.Ceiling(n / (double)cols);
        }
        bool crowded = height > 0 && (height - (rows - 1) * 6) / rows < MinProfileRow;
        ProfilesGrid.Columns = cols;
        ProfilesGrid.Rows = rows;
        ProfilesGrid.RowHeight = crowded ? 52 : double.NaN;
        ProfilesScroll.VerticalScrollMode = crowded ? ScrollMode.Enabled : ScrollMode.Disabled;
        ProfilesScroll.VerticalScrollBarVisibility = crowded ? ScrollBarVisibility.Auto : ScrollBarVisibility.Disabled;
        ProfilesGrid.InvalidateMeasure();
        ProfilesGrid.InvalidateArrange();
    }

    private async Task RequestDeleteProfile(string name)
    {
        bool ok = await ConfirmDialog($"Delete “{name}”?", "This custom profile will be removed. This can't be undone.", "Delete");
        if (ok) await DeleteProfile(name);
    }

    // Profile loads run one at a time and the newest click wins: quick clicks used to send
    // overlapping requests whose answers could arrive (and be applied) out of order.
    private string? _queuedProfile;
    private bool _profileLoading;

    /// <summary>Load a profile. False if a newer click replaced it before it was sent, or it failed.</summary>
    private async Task<bool> LoadProfile(string name)
    {
        if (_profileLoading)
        {
            _queuedProfile = name;
            return false;
        }
        _profileLoading = true;
        bool ok;
        try
        {
            ok = await LoadProfileOnce(name);
            while (_queuedProfile != null)
            {
                var next = _queuedProfile;
                _queuedProfile = null;
                ok = false;
                if (await LoadProfileOnce(next)) Toast($"{next} loaded");
            }
        }
        finally
        {
            _profileLoading = false;
            RenderEditBar();
        }
        return ok;
    }

    private async Task<bool> LoadProfileOnce(string name)
    {
        try
        {
            var data = await _api.PostAsync("/api/profile/load", new JsonObject { ["name"] = name });
            if (data != null && data.Bool("success") && data["profile"] is JsonObject prof)
            {
                _effect = prof.Str("effect");  // before the name, so no render sees the new name with the old effect
                _activeProfile = name;
                var studio = data.Strings("studio_profiles");
                if (studio.Count > 0) _studioProfiles = studio;
                UpdateFullUiState(new JsonObject
                {
                    ["owner"] = "NYXCORE",
                    ["ols_running"] = true,
                    ["effect"] = prof.Str("effect"),
                    ["speed"] = prof.Num("speed", 1),
                    ["brightness"] = prof.Num("brightness", 1),
                    ["zone_colors"] = prof["zone_colors"]?.DeepClone(),
                    ["live_colors"] = prof["zone_colors"]?.DeepClone(),
                });
                MarkActiveEffect(prof.Str("effect"));
                RenderProfilesList();
                return true;
            }
            Toast($"Couldn't load {name}", "error");
        }
        catch (Exception e)
        {
            Log.Error("LoadProfile", e);
            Toast($"Couldn't load {name}", "error");
        }
        return false;
    }

    /// <summary>Returns an error message, or null on success.</summary>
    private async Task<string?> SaveCurrentProfile(string name)
    {
        try
        {
            // No settings sent: the engine saves what is running now.
            var data = await _api.PostAsync("/api/profile/save", new JsonObject { ["name"] = name });
            if (data == null || !data.Bool("success")) return data?.Str("error", "Couldn't save the profile.") ?? "Couldn't save the profile.";
            _activeProfile = name;
            var pd = data.Objects("profiles_data");
            if (pd.Count > 0) _profilesData = pd;
            var studio = data.Strings("studio_profiles");
            if (studio.Count > 0) _studioProfiles = studio;
            RenderProfilesList();
            Toast($"Saved “{name}”", "success");
            return null;
        }
        catch (Exception e)
        {
            Log.Error("SaveCurrentProfile", e);
            return "Couldn't save the profile.";
        }
    }

    private async Task DeleteProfile(string name)
    {
        try
        {
            var data = await _api.PostAsync("/api/profile/delete", new JsonObject { ["name"] = name });
            if (data != null && data.Bool("success"))
            {
                var pd = data.Objects("profiles_data");
                _profilesData = data.Has("profiles_data") ? pd : _profilesData.Where(p => p.Str("name") != name).ToList();
                var studio = data.Strings("studio_profiles");
                if (data.Has("studio_profiles")) _studioProfiles = studio;
                if (_activeProfile == name) _activeProfile = "";
                RenderProfilesList();
                Toast($"Deleted “{name}”");
            }
            else Toast($"Couldn't delete {name}", "error");
        }
        catch (Exception e) { Log.Error("DeleteProfile", e); }
    }
}
