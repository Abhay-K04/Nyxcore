using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Nodes;
using System.Threading.Tasks;
using Microsoft.UI.Text;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Nyxcore.Studio.Services;

namespace Nyxcore.Studio;

/// <summary>Library tab: every effect and profile, filters, search, custom effects and profiles, swap-and-save bar.</summary>
public sealed partial class MainWindow
{
    private static readonly string[] LibEffectFilters = { "All", "Signature", "Calm", "Flow", "Energetic", "Nature", "Reactive", "Custom" };
    private static readonly (string Id, string Label)[] LibProfileFilters =
        { ("all", "All"), ("exclusive", "Exclusive"), ("classic", "Classic"), ("new", "New"), ("yours", "Yours") };

    private List<JsonObject> _libEffects = new();
    private List<JsonObject> _libCustomEffects = new();
    private List<JsonObject> _libPatterns = new();
    private bool _libLoaded;
    private string _libEffectChip = "All";
    private string _libEffectQuery = "";
    private string _libProfileChip = "all";
    private string _libProfileQuery = "";

    private void SetupLibrary()
    {
        LibEffectSearchIcon.Content = Icons.Make("search", 16, Ui.Res("NxText3"));
        LibProfileSearchIcon.Content = Icons.Make("search", 16, Ui.Res("NxText3"));
        Ui.FocusRing(LibEffectSearchField, LibEffectSearch);
        Ui.FocusRing(LibProfileSearchField, LibProfileSearch);

        BtnNewEffect.Content = Ui.IconLabel(BtnNewEffect, "plus", "Create effect");
        BtnNewProfile.Content = Ui.IconLabel(BtnNewProfile, "plus", "Create profile");
        BtnNewEffect.Click += async (_, _) =>
        {
            if (!_libLoaded) await LoadLibrary();
            OpenEffectEditor(null);
        };
        BtnNewProfile.Click += async (_, _) => await OpenProfileEditor(null, false);

        LibEffectSearch.TextChanged += (_, _) =>
        {
            _libEffectQuery = LibEffectSearch.Text.Trim().ToLowerInvariant();
            RenderLibEffects();
        };
        LibProfileSearch.TextChanged += (_, _) =>
        {
            _libProfileQuery = LibProfileSearch.Text.Trim().ToLowerInvariant();
            RenderLibProfiles();
        };

        EditBarSave.Click += async (_, _) => await SaveEffectToActiveProfile();
        EditBarSaveNew.Click += async (_, _) =>
        {
            var st = ActiveProfileState();
            if (st == null) return;
            var copy = (JsonObject)st.Value.Profile.DeepClone();
            copy["effect"] = _effect;
            await OpenProfileEditor(copy, true);
        };
        EditBarRevert.Click += async (_, _) =>
        {
            var st = ActiveProfileState();
            if (st == null) return;
            var n = st.Value.Profile.Str("name");
            if (await LoadProfile(n)) Toast($"{n} restored");
        };
    }

    private bool IsCustomEffect(string name) =>
        _libCustomEffects.Any(e => string.Equals(e.Str("name"), name, StringComparison.OrdinalIgnoreCase));

    private static string PatternLabel(string id) => string.IsNullOrEmpty(id) ? "" : char.ToUpperInvariant(id[0]) + id[1..];

    private void RenderLibrary()
    {
        if (!_libLoaded) return;
        RenderLibEffects();
        RenderLibProfiles();
        RenderEditBar();
    }

    private async Task LoadLibrary()
    {
        try
        {
            var data = await _api.GetAsync("/api/library");
            ApplyLibraryPayload(data);
        }
        catch (Exception e)
        {
            Log.Error("LoadLibrary", e);
            Toast("Couldn't load the Library", "error");
        }
    }

    private void ApplyLibraryPayload(JsonObject? data)
    {
        if (data == null) return;
        if (data.Has("effects")) _libEffects = data.Objects("effects");
        if (data.Has("custom_effects")) _libCustomEffects = data.Objects("custom_effects");
        if (data.Has("patterns")) _libPatterns = data.Objects("patterns");
        if (data.Has("exclusive_effects")) _exclusiveEffects = data.Strings("exclusive_effects").Concat(new[] { "Vanguard Protocol" }).ToList();
        var owners = data.Map("exclusive_owners");
        if (owners.Count > 0) _exclusiveOwners = owners;
        if (data.Has("event_driven_effects")) _eventDrivenEffects = data.Strings("event_driven_effects");
        _libLoaded = true;
        _deckSignature = "";  // custom-effect icons may have changed
        RenderLibrary();
        ApplyStudioLists(data);
        RenderEffectsList();
    }

    // ================================================================= edit bar

    private void RenderEditBar()
    {
        var st = ActiveProfileState();
        if (st == null)
        {
            EditBar.Visibility = Visibility.Collapsed;
            return;
        }
        var (p, edited) = st.Value;
        if (edited) Perf.Count("EditBarEdited");
        var name = p.Str("name");
        var pe = p.Str("effect");
        bool exclusive = p.Bool("exclusive") || _exclusiveEffects.Contains(pe);
        EditBar.Visibility = Visibility.Visible;
        EditBar.BorderBrush = edited ? Ui.Solid("#732DD4EE") : Ui.Res("NxBorder");
        EditBar.Background = edited ? Ui.Res("NxAccentSoft") : Ui.Res("NxSurface2");
        EditBarText.Foreground = edited ? Ui.Res("NxText") : Ui.Res("NxText2");
        EditBarText.Text = edited
            ? $"{name}: effect changed from {pe} to {_effect}. Colours kept."
            : exclusive
                ? $"{name} is an exclusive profile. Its effect is locked to {pe}."
                : $"{name} is loaded. Pick an effect on the left to try it with these colours.";
        EditBarSave.Visibility = edited && !p.Bool("builtin") ? Visibility.Visible : Visibility.Collapsed;
        EditBarSaveNew.Visibility = edited && !exclusive ? Visibility.Visible : Visibility.Collapsed;
        EditBarRevert.Visibility = edited ? Visibility.Visible : Visibility.Collapsed;
    }

    private async Task SaveEffectToActiveProfile()
    {
        var st = ActiveProfileState();
        if (st == null) return;
        var p = st.Value.Profile;
        try
        {
            var data = await _api.PostAsync("/api/profile/save", new JsonObject
            {
                ["name"] = p.Str("name"),
                ["original_name"] = p.Str("name"),
                ["effect"] = _effect,
                ["zone_colors"] = p["zone_colors"]?.DeepClone(),
                ["speed"] = p.Num("speed", 1),
                ["brightness"] = p.Num("brightness", 1),
            });
            if (data == null || !data.Bool("success"))
            {
                Toast(data?.Str("error", "Couldn't save the profile.") ?? "Couldn't save the profile.", "error");
                return;
            }
            ApplyStudioLists(data);
            Toast($"Saved {_effect} to “{p.Str("name")}”", "success");
        }
        catch (Exception e)
        {
            Log.Error("SaveEffectToActiveProfile", e);
            Toast("Couldn't save the profile.", "error");
        }
    }

    // ================================================================= chips

    private void RenderChips(StackPanel row, IEnumerable<(string Id, string Label)> items, string active, Action<string> onPick)
    {
        if (row.Tag as string == active && row.Children.Count > 0) return;
        row.Tag = active;
        row.Children.Clear();
        foreach (var (id, label) in items)
        {
            bool on = id == active;
            var chip = new Button { Style = Ui.Style("NxChip"), Content = label };
            if (on)
            {
                chip.Background = Ui.Res("NxAccent");
                chip.BorderBrush = Ui.Res("NxAccent");
                chip.Foreground = Ui.Res("NxAccentInk");
            }
            else
            {
                chip.PointerEntered += (_, _) => { chip.Foreground = Ui.Res("NxText"); chip.BorderBrush = Ui.Res("NxBorderStrong"); };
                chip.PointerExited += (_, _) => { chip.Foreground = Ui.Res("NxText2"); chip.BorderBrush = Ui.Res("NxBorder"); };
            }
            var pick = id;
            chip.Click += (_, _) => onPick(pick);
            row.Children.Add(chip);
        }
    }

    // ================================================================= effects

    private sealed record LibEffect(string Name, string Category, string Description, bool Custom, bool Studio, bool OwnColors, JsonObject? Def);

    private List<LibEffect> LibEffectItems()
    {
        var builtins = _libEffects
            .Select(e => new LibEffect(e.Str("name"), e.Str("category", "Flow"), e.Str("description"), false,
                e.Bool("studio", true), e.Bool("own_colors"), null))
            .OrderByDescending(e => e.Category == "Signature")
            .ToList();
        var customs = _libCustomEffects.Select(e => new LibEffect(e.Str("name"), "Custom",
            $"{PatternLabel(e.Str("pattern"))} pattern · {e.Colors("colors").Count} colours", true, false, true, e));
        return builtins.Concat(customs).ToList();
    }

    private void RenderLibEffects()
    {
        using var perfScope = Perf.Measure("RenderLibEffects");
        RenderChips(LibEffectChips, LibEffectFilters.Select(f => (f, f)), _libEffectChip, id =>
        {
            _libEffectChip = id;
            RenderLibEffects();
        });
        var all = LibEffectItems();
        SetTitleWithCount(LibEffectsTitle, "layers", "Effects", all.Count);
        var q = _libEffectQuery;
        var items = all.Where(e => (_libEffectChip == "All" || e.Category == _libEffectChip) &&
                                   (q.Length == 0 || e.Name.ToLowerInvariant().Contains(q) || e.Description.ToLowerInvariant().Contains(q))).ToList();
        bool locked = _exclusiveEffects.Contains(_effect);
        Reconcile(LibEffectsGrid, _libEffectCards, items.Select(e =>
        {
            bool active = e.Name == _effect;
            var key = $"{e.Name}|{e.Category}|{e.Description}|{e.Custom}|{e.Studio}|{e.OwnColors}|{e.Def?.ToJsonString()}|{active}|{locked && !active}";
            return (key, (Func<FrameworkElement>)(() => BuildLibEffectCard(e, locked)));
        }).ToList());
        LibEffectsEmpty.Visibility = items.Count > 0 ? Visibility.Collapsed : Visibility.Visible;
        LibEffectsEmpty.Text = _libEffectChip == "Custom" && q.Length == 0
            ? "You haven't made any effects yet. Use Create effect to make one."
            : "No effects match.";
    }

    private readonly Dictionary<string, FrameworkElement> _libEffectCards = new();
    private readonly Dictionary<string, FrameworkElement> _libProfileCards = new();

    private void SetTitleWithCount(StackPanel title, string icon, string text, int count)
    {
        var sig = $"{icon}|{text}|{count}";
        if (title.Tag as string == sig) return;
        title.Tag = sig;
        title.Children.Clear();
        title.Children.Add(Icons.Make(icon, 17, Ui.Res("NxText3")));
        title.Children.Add(new TextBlock { Text = text, Style = Ui.Style("NxTitle") });
        title.Children.Add(new Border
        {
            Style = Ui.Style("NxCount"),
            Margin = new Thickness(2, 0, 0, 0),
            Child = new TextBlock { Text = count.ToString(), FontFamily = Ui.Font("NxFontMono"), FontSize = 11, FontWeight = FontWeights.SemiBold, Foreground = Ui.Res("NxText2") },
        });
    }

    private static readonly Dictionary<string, (string Fg, string Bg)> TagColors = new()
    {
        ["calm"] = ("#93C5FD", "#2460A5FA"), ["flow"] = ("#67E8F9", "#212DD4EE"), ["energetic"] = ("#FDA4AF", "#24FB7185"),
        ["nature"] = ("#86EFAC", "#2434D399"), ["reactive"] = ("#FCD34D", "#24FBBF24"), ["signature"] = ("#F0ABFC", "#2EA855F7"),
        ["custom"] = ("#C4B5FD", "#29A78BFA"), ["yours"] = ("#C4B5FD", "#29A78BFA"), ["new"] = ("#F5C04A", "#21F5C04A"),
        ["classic"] = ("#A4ADBE", "#212633"), ["on"] = ("#04212A", "#2DD4EE"), ["exclusive"] = ("#2A1E00", "#F5C04A"),
        ["plain"] = ("#A4ADBE", "#212633"),
    };

    private static Border Tag(string text, string kind)
    {
        var (fg, bg) = TagColors.TryGetValue(kind, out var c) ? c : TagColors["plain"];
        Brush background = Ui.Solid(bg);
        if (kind == "signature")
        {
            var g = new LinearGradientBrush { StartPoint = new Windows.Foundation.Point(0, 0.5), EndPoint = new Windows.Foundation.Point(1, 0.5) };
            g.GradientStops.Add(new GradientStop { Color = Ui.Hex("#2ED946EF"), Offset = 0 });
            g.GradientStops.Add(new GradientStop { Color = Ui.Hex("#2E6366F1"), Offset = 1 });
            background = g;
        }
        return new Border
        {
            Height = 19,
            Padding = new Thickness(7, 0, 7, 0),
            CornerRadius = new CornerRadius(10),
            Background = background,
            Child = new TextBlock
            {
                Text = text,
                FontSize = 10.5,
                FontWeight = FontWeights.Bold,
                CharacterSpacing = 20,
                Foreground = Ui.Solid(fg),
                VerticalAlignment = VerticalAlignment.Center,
            },
        };
    }

    /// <summary>A Library card: icon tile, title, two-line description, tags, optional colour strip and hover actions.</summary>
    private Grid LibCard(string emoji, string title, string desc, string descColor, IEnumerable<Border> tags, Brush? strip,
        bool active, bool exclusive, bool dim, Action onClick, string tooltip, (string Icon, string Label, bool Danger, Func<Task> Run)[] actions)
    {
        var host = new Grid();
        var main = new Button
        {
            Style = Ui.Style("NxPlain"),
            CornerRadius = new CornerRadius(12),
            Padding = new Thickness(0),
            HorizontalAlignment = HorizontalAlignment.Stretch,
            VerticalAlignment = VerticalAlignment.Stretch,
            HorizontalContentAlignment = HorizontalAlignment.Stretch,
            VerticalContentAlignment = VerticalAlignment.Stretch,
            MinHeight = 92,
            Opacity = dim ? 0.42 : 1,
        };
        Brush bg = Ui.Res("NxSurface2");
        Brush border = Ui.Res("NxBorder");
        if (exclusive)
        {
            bg = VerticalTint("#17F5C04A", "#05F5C04A");
            border = active ? Ui.Res("NxGold") : Ui.Solid("#73F5C04A");
        }
        else if (active)
        {
            bg = VerticalTint("#1A2DD4EE", "#082DD4EE");
            border = Ui.Solid("#A62DD4EE");
        }
        main.Background = bg;
        main.BorderBrush = border;
        ToolTipService.SetToolTip(main, tooltip);
        AutomationName(main, title);

        var content = new Grid();
        var row = new Grid { ColumnSpacing = 12, Padding = new Thickness(14, 12, 14, 16) };
        row.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
        row.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        var iconBox = new Border
        {
            Width = 38,
            Height = 38,
            CornerRadius = new CornerRadius(10),
            Background = Ui.Res("NxSurface3"),
            VerticalAlignment = VerticalAlignment.Top,
            Child = Ui.Emoji(emoji, 19),
        };
        row.Children.Add(iconBox);
        var text = new StackPanel { Spacing = 3 };
        Grid.SetColumn(text, 1);
        var titleTb = Ui.Text(title, 13.5, exclusive ? "NxGold" : "NxText", FontWeights.SemiBold);
        if (actions.Length > 0) titleTb.Margin = new Thickness(0, 0, 60, 0);
        text.Children.Add(titleTb);
        text.Children.Add(new TextBlock
        {
            Text = desc,
            FontSize = 12,
            Foreground = Ui.Res(descColor),
            TextWrapping = TextWrapping.Wrap,
            MaxLines = 2,
            TextTrimming = TextTrimming.CharacterEllipsis,
            LineHeight = 16,
        });
        var tagRow = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 5, Margin = new Thickness(0, 4, 0, 0) };
        foreach (var t in tags) tagRow.Children.Add(t);
        text.Children.Add(tagRow);
        row.Children.Add(text);
        content.Children.Add(row);
        if (strip != null)
        {
            content.Children.Add(new Border
            {
                Height = 5,
                VerticalAlignment = VerticalAlignment.Bottom,
                Background = strip,
                CornerRadius = new CornerRadius(0, 0, 11, 11),
            });
        }
        main.Content = content;
        main.Click += (_, _) => onClick();
        host.Children.Add(main);

        if (actions.Length > 0)
        {
            var box = new StackPanel
            {
                Orientation = Orientation.Horizontal,
                Spacing = 2,
                HorizontalAlignment = HorizontalAlignment.Right,
                VerticalAlignment = VerticalAlignment.Top,
                Margin = new Thickness(0, 6, 6, 0),
                Opacity = 0,
            };
            foreach (var a in actions)
            {
                var btn = new Button { Style = Ui.Style("NxIconButton"), Width = 28, Height = 28, Background = Ui.Res("NxSurface3") };
                btn.Content = Icons.Bind(a.Icon, 15, btn);
                ToolTipService.SetToolTip(btn, a.Label);
                AutomationName(btn, a.Label);
                var run = a.Run;
                btn.Click += async (_, _) => await run();
                if (a.Danger)
                {
                    btn.PointerEntered += (_, _) => { btn.Foreground = Ui.Res("NxDanger"); btn.Background = Ui.Res("NxDangerSoft"); };
                    btn.PointerExited += (_, _) => { btn.Foreground = Ui.Res("NxText2"); btn.Background = Ui.Res("NxSurface3"); };
                }
                btn.GotFocus += (_, _) => box.Opacity = 1;
                box.Children.Add(btn);
            }
            host.PointerEntered += (_, _) => box.Opacity = 1;
            host.PointerExited += (_, _) => box.Opacity = 0;
            host.Children.Add(box);
        }
        return host;
    }

    private static Brush VerticalTint(string top, string bottom)
    {
        // A tint over surface-2: blend the tint into the surface colour ourselves (no layered backgrounds in XAML).
        var s = Ui.Hex("#181C25");
        Windows.UI.Color Mix(string hex)
        {
            var t = Ui.Hex(hex);
            double a = t.A / 255.0;
            return Ui.Rgb((int)(s.R * (1 - a) + t.R * a), (int)(s.G * (1 - a) + t.G * a), (int)(s.B * (1 - a) + t.B * a));
        }
        var g = new LinearGradientBrush { StartPoint = new Windows.Foundation.Point(0.5, 0), EndPoint = new Windows.Foundation.Point(0.5, 1) };
        g.GradientStops.Add(new GradientStop { Color = Mix(top), Offset = 0 });
        g.GradientStops.Add(new GradientStop { Color = Mix(bottom), Offset = 1 });
        return g;
    }

    private FrameworkElement BuildLibEffectCard(LibEffect e, bool locked)
    {
        bool active = e.Name == _effect;
        var tags = new List<Border> { Tag(e.Category, e.Category.ToLowerInvariant()) };
        if (e.Custom || e.OwnColors) tags.Add(Tag("Own colours", "plain"));
        if (!e.Custom && !e.Studio) tags.Add(Tag("New", "new"));
        if (active) tags.Add(Tag("Running", "on"));
        var actions = e.Custom
            ? new (string, string, bool, Func<Task>)[]
            {
                ("pencil", $"Edit {e.Name}", false, () => { OpenEffectEditor(e.Def); return Task.CompletedTask; }),
                ("trash", $"Delete {e.Name}", true, () => RequestDeleteCustomEffect(e.Def!)),
            }
            : Array.Empty<(string, string, bool, Func<Task>)>();
        return LibCard(Icons.Effect(e.Name, e.Custom), e.Name, e.Description, "NxText3", tags,
            e.Custom ? Ui.Gradient(e.Def!.Colors("colors")) : null, active, false, locked && !active,
            () => _ = ApplyLibEffect(e.Name), $"Apply {e.Name}", actions);
    }

    private async Task ApplyLibEffect(string name)
    {
        // A loaded profile stays loaded: its colours, speed and brightness are kept, only the effect changes.
        if (EffectChangeLocked(name)) return;
        var st = ActiveProfileState();
        _effect = name;
        MarkActiveEffect(name);
        await PostEffectUpdate(new JsonObject { ["effect"] = name });
        if (IsCustomEffect(name)) await FetchStatus();  // a custom effect brings its own speed
        RenderProfilesList();
        var info = _libEffects.FirstOrDefault(x => x.Str("name") == name);
        bool own = IsCustomEffect(name) || (info?.Bool("own_colors") ?? false);
        if (st != null)
        {
            var pn = st.Value.Profile.Str("name");
            Toast(own ? $"{name} on {pn} (this effect uses its own colours)" : $"{name} on {pn}, colours kept");
        }
        else Toast($"{name} applied");
    }

    private async Task RequestDeleteCustomEffect(JsonObject def)
    {
        var name = def.Str("name");
        int users = _profilesData.Count(p => string.Equals(p.Str("effect"), name, StringComparison.OrdinalIgnoreCase));
        var extra = users > 0 ? $" {(users == 1 ? "1 profile uses" : users + " profiles use")} it and will show Static instead." : "";
        bool ok = await ConfirmDialog($"Delete “{name}”?", $"This custom effect will be removed. This can't be undone.{extra}", "Delete");
        if (!ok) return;
        try
        {
            var data = await _api.PostAsync("/api/custom-effect/delete", new JsonObject { ["name"] = name });
            ApplyLibraryPayload(data);
            if (data != null && data.Bool("success"))
            {
                Toast($"Deleted “{name}”");
                if (data.Str("effect") != _effect) await FetchStatus();
            }
            else Toast($"Couldn't delete {name}", "error");
        }
        catch (Exception e)
        {
            Log.Error("DeleteCustomEffect", e);
            Toast($"Couldn't delete {name}", "error");
        }
    }

    // ================================================================= profiles

    private string ProfileGroup(JsonObject p)
    {
        if (!p.Bool("builtin")) return "yours";
        if (p.Bool("exclusive") || _exclusiveEffects.Contains(p.Str("effect"))) return "exclusive";
        return p.Str("collection") == "library" ? "new" : "classic";
    }

    private void RenderLibProfiles()
    {
        using var perfScope = Perf.Measure("RenderLibProfiles");
        RenderChips(LibProfileChips, LibProfileFilters, _libProfileChip, id =>
        {
            _libProfileChip = id;
            RenderLibProfiles();
        });
        SetTitleWithCount(LibProfilesTitle, "bookmark", "Profiles", _profilesData.Count);
        var q = _libProfileQuery;
        var order = new Dictionary<string, int> { ["exclusive"] = 0, ["yours"] = 1, ["new"] = 2, ["classic"] = 3 };
        var items = _profilesData
            .Where(p => (_libProfileChip == "all" || ProfileGroup(p) == _libProfileChip) &&
                        (q.Length == 0 || p.Str("name").ToLowerInvariant().Contains(q) || p.Str("effect").ToLowerInvariant().Contains(q)))
            .OrderBy(p => order[ProfileGroup(p)])
            .ThenBy(p => p.Str("name"), StringComparer.Create(System.Globalization.CultureInfo.CurrentCulture, true))
            .ToList();
        Reconcile(LibProfilesGrid, _libProfileCards, items.Select(p =>
        {
            var name = p.Str("name");
            bool active = name == _activeProfile;
            var key = $"{p.ToJsonString()}|{active}|{(active ? _effect : "")}|{ProfileGroup(p)}|{IsCustomEffect(p.Str("effect"))}|{_exclusiveEffects.Contains(p.Str("effect"))}";
            return (key, (Func<FrameworkElement>)(() => BuildLibProfileCard(p)));
        }).ToList());
        LibProfilesEmpty.Visibility = items.Count > 0 ? Visibility.Collapsed : Visibility.Visible;
        LibProfilesEmpty.Text = _libProfileChip == "yours" && q.Length == 0
            ? "You haven't made any profiles yet. Use Create profile, or copy one you like."
            : "No profiles match.";
        RenderEditBar();
    }

    private FrameworkElement BuildLibProfileCard(JsonObject p)
    {
        var name = p.Str("name");
        var effect = p.Str("effect");
        bool active = name == _activeProfile;
        bool exclusive = _exclusiveEffects.Contains(effect);
        var group = ProfileGroup(p);
        string desc = $"{Icons.Effect(effect, IsCustomEffect(effect))} {effect} · {p.Num("speed", 1):0.0}x · {Math.Round(p.Num("brightness", 1) * 100)}%";
        string descColor = exclusive ? "NxGold" : "NxText3";
        var st = active ? ActiveProfileState() : null;
        if (st is { Edited: true })
        {
            desc = $"{effect} → {_effect} (not saved)";
            descColor = "NxAccent";
        }
        var tags = new List<Border>
        {
            Tag(group switch { "yours" => "Yours", "new" => "New", "classic" => "Classic", _ => "Exclusive" }, group),
        };
        if (active) tags.Add(Tag("Running", "on"));

        var actions = new List<(string, string, bool, Func<Task>)>();
        if (p.Bool("builtin"))
        {
            if (!exclusive) actions.Add(("copy", $"Make a copy of {name} to edit", false, () => OpenProfileEditor(p, true)));
        }
        else
        {
            actions.Add(("pencil", $"Edit {name}", false, () => OpenProfileEditor(p, false)));
            actions.Add(("trash", $"Delete {name}", true, () => RequestDeleteProfile(name)));
        }
        return LibCard(Icons.Profile(name), name, desc, descColor, tags, Ui.Gradient(p.Colors("zone_colors")),
            active, group == "exclusive", false, async () =>
            {
                _activeProfile = name;
                RenderProfilesList();
                if (await LoadProfile(name)) Toast($"{name} loaded");
            }, $"Load {name}", actions.ToArray());
    }
}
