using System;
using System.Collections.Generic;
using Microsoft.UI;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Markup;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Shapes;

namespace Nyxcore.Studio.Services;

/// <summary>The Studio's stroke icon set (24x24 grid, 1.8 stroke, round caps), as XAML paths.</summary>
public static class Icons
{
    private static readonly Dictionary<string, string> Paths = new()
    {
        // Generated from the Studio page's SVG icon set (24x24, stroke 1.8).
        ["sliders"] = "M4 21 v-7 M4 10 V3 M12 21 v-9 M12 8 V3 M20 21 v-5 M20 12 V3 M1 14 h6 M9 8 h6 M17 16 h6",
        ["tray"] = "M12 3 v11 M7.5 9.5 L12 14 l4.5 -4.5 M4 15 v3 a2,2 0 0 0 2,2 h12 a2,2 0 0 0 2,-2 v-3",
        ["power"] = "M12 2.5 v9 M18.36 6.64 a9,9 0 1 1 -12.73,0",
        ["dice"] = "M7,3.5 h10 a3.5,3.5 0 0 1 3.5,3.5 v10 a3.5,3.5 0 0 1 -3.5,3.5 h-10 a3.5,3.5 0 0 1 -3.5,-3.5 v-10 a3.5,3.5 0 0 1 3.5,-3.5 Z M7.4,8.5 a1.1,1.1 0 1 0 2.2,0 a1.1,1.1 0 1 0 -2.2,0 Z M14.4,15.5 a1.1,1.1 0 1 0 2.2,0 a1.1,1.1 0 1 0 -2.2,0 Z M10.9,12 a1.1,1.1 0 1 0 2.2,0 a1.1,1.1 0 1 0 -2.2,0 Z",
        ["sparkles"] = "M11 3.5 L12.9 9 l5.6 1.9 l-5.6 1.9 L11 18.4 l-1.9 -5.6 l-5.6 -1.9 L9.1 9 Z M18.5 3 v4 M16.5 5 h4",
        ["plus"] = "M12 5 v14 M5 12 h14",
        ["trash"] = "M4 7 h16 M9.5 7 V4.5 h5 V7 M6.5 7 l0.9 12.5 a1,1 0 0 0 1,0.9 h7.2 a1,1 0 0 0 1,-0.9 L17.5 7 M10 11 v5.5 M14 11 v5.5",
        ["search"] = "M4.5,11 a6.5,6.5 0 1 0 13,0 a6.5,6.5 0 1 0 -13,0 Z M20 20 l-4.2 -4.2",
        ["bolt"] = "M13 2.5 L4.5 13.5 h6.5 l-1 8 l8.5 -11 H12 Z",
        ["swap"] = "M4 8 h14 l-3.5 -3.5 M20 16 H6 l3.5 3.5",
        ["x"] = "M18 6 L6 18 M6 6 l12 12",
        ["check"] = "M5 12.5 l4.5 4.5 L19 7.5",
        ["palette"] = "M12 3.5 a8.5,8.5 0 1 0 0,17 c1.1 0 1.7 -0.8 1.7 -1.6 c0 -1.1 -0.9 -1.4 -0.9 -2.4 c0 -0.9 0.7 -1.5 1.6 -1.5 h2.1 a4,4 0 0 0 4,-4 c0 -4.2 -3.8 -7.5 -8.5 -7.5 Z M6.7,11 a1.1,1.1 0 1 0 2.2,0 a1.1,1.1 0 1 0 -2.2,0 Z M9.4,7.4 a1.1,1.1 0 1 0 2.2,0 a1.1,1.1 0 1 0 -2.2,0 Z M13.9,7.8 a1.1,1.1 0 1 0 2.2,0 a1.1,1.1 0 1 0 -2.2,0 Z",
        ["layers"] = "M12 3.5 l8.5 4.5 l-8.5 4.5 L3.5 8 Z M3.5 12 l8.5 4.5 l8.5 -4.5 M3.5 16 l8.5 4.5 l8.5 -4.5",
        ["bookmark"] = "M6.5 3.5 h11 a1,1 0 0 1 1,1 v16 l-6.5 -4.2 l-6.5 4.2 v-16 a1,1 0 0 1 1,-1 Z",
        ["grid"] = "M5.1,3.5 h3.8 a1.6,1.6 0 0 1 1.6,1.6 v3.8 a1.6,1.6 0 0 1 -1.6,1.6 h-3.8 a1.6,1.6 0 0 1 -1.6,-1.6 v-3.8 a1.6,1.6 0 0 1 1.6,-1.6 Z M15.1,3.5 h3.8 a1.6,1.6 0 0 1 1.6,1.6 v3.8 a1.6,1.6 0 0 1 -1.6,1.6 h-3.8 a1.6,1.6 0 0 1 -1.6,-1.6 v-3.8 a1.6,1.6 0 0 1 1.6,-1.6 Z M5.1,13.5 h3.8 a1.6,1.6 0 0 1 1.6,1.6 v3.8 a1.6,1.6 0 0 1 -1.6,1.6 h-3.8 a1.6,1.6 0 0 1 -1.6,-1.6 v-3.8 a1.6,1.6 0 0 1 1.6,-1.6 Z M15.1,13.5 h3.8 a1.6,1.6 0 0 1 1.6,1.6 v3.8 a1.6,1.6 0 0 1 -1.6,1.6 h-3.8 a1.6,1.6 0 0 1 -1.6,-1.6 v-3.8 a1.6,1.6 0 0 1 1.6,-1.6 Z",
        ["pencil"] = "M4 20 h4 L19 9 a2.8,2.8 0 0 0 -4,-4 L4 16 Z M13.5 6.5 l4 4",
        ["copy"] = "M11,8.5 h7 a2.5,2.5 0 0 1 2.5,2.5 v7 a2.5,2.5 0 0 1 -2.5,2.5 h-7 a2.5,2.5 0 0 1 -2.5,-2.5 v-7 a2.5,2.5 0 0 1 2.5,-2.5 Z M15.5 8.5 v-2 a3,3 0 0 0 -3,-3 h-6 a3,3 0 0 0 -3,3 v6 a3,3 0 0 0 3,3 h2",
        ["play"] = "M7 4.8 v14.4 a0.8,0.8 0 0 0 1.2,0.7 l11.3 -7.2 a0.8,0.8 0 0 0 0,-1.4 L8.2 4.1 A0.8,0.8 0 0 0 7,4.8 Z",
        ["keyboard"] = "M5,5.5 h14 a2.5,2.5 0 0 1 2.5,2.5 v8 a2.5,2.5 0 0 1 -2.5,2.5 h-14 a2.5,2.5 0 0 1 -2.5,-2.5 v-8 a2.5,2.5 0 0 1 2.5,-2.5 Z M6.5 9.5 h0.01 M10 9.5 h0.01 M14 9.5 h0.01 M17.5 9.5 h0.01 M6.5 13 h0.01 M17.5 13 h0.01 M9 15.5 h6",
    };

    /// <summary>A size x size icon drawn with the given brush.</summary>
    public static FrameworkElement Make(string name, double size, Brush brush, double stroke = 1.8)
    {
        var (box, path) = Build(name, size, stroke);
        path.Stroke = brush;
        return box;
    }

    /// <summary>An icon whose colour follows a control's Foreground (like SVG currentColor).</summary>
    public static FrameworkElement Bind(string name, double size, Control source, double stroke = 1.8)
    {
        var (box, path) = Build(name, size, stroke);
        path.SetBinding(Shape.StrokeProperty, new Microsoft.UI.Xaml.Data.Binding
        {
            Source = source,
            Path = new PropertyPath("Foreground"),
        });
        return box;
    }

    private static (Viewbox, Path) Build(string name, double size, double stroke)
    {
        var path = (Path)XamlReader.Load(
            "<Path xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' Data='" + Paths[name] + "'/>");
        path.StrokeThickness = stroke;
        path.StrokeStartLineCap = PenLineCap.Round;
        path.StrokeEndLineCap = PenLineCap.Round;
        path.StrokeLineJoin = PenLineJoin.Round;
        var canvas = new Canvas { Width = 24, Height = 24 };
        canvas.Children.Add(path);
        return (new Viewbox { Width = size, Height = size, Child = canvas, IsHitTestVisible = false }, path);
    }

    // ----------------------------------------------------------------- emoji

    public const string CustomEffectIcon = "🎛️";

    public static readonly Dictionary<string, string> Effects = new()
    {
        ["Static"] = "💡", ["Breathing"] = "🫁", ["Color Wave"] = "🌊", ["Spectrum Cycle"] = "🌈", ["Rainbow Cycle"] = "🌈",
        ["Flip Board"] = "🎴", ["RGB Split"] = "👓", ["Prismatic Aurora"] = "🌌", ["Northern Lights"] = "🌌",
        ["Plasma Pulse"] = "🔮", ["Cyber Glitch"] = "⚡", ["Cosmic Starlight"] = "✨", ["Starlight Twinkle"] = "✨",
        ["Starfield Twinkle"] = "✨", ["Solar Flare"] = "🔥", ["Fire & Embers"] = "🔥", ["Emergency Glitch"] = "🚨",
        ["Emergency Strobe"] = "🚨", ["Binary Cascade"] = "🟢", ["Digital Cascade"] = "🟢", ["Matrix Green"] = "🟢",
        ["Neon Core"] = "💡", ["Reactive Typing"] = "⌨️", ["Apex Overdrive"] = "⚡", ["Eclipse Protocol"] = "🌘",
        ["Rift Engine"] = "🌀", ["Dragonfire"] = "🐉", ["Target Lock"] = "🎯", ["Lava Lamp"] = "🫧", ["Shatter"] = "💎",
        ["Thunderstorm"] = "⛈️", ["Ink Drop"] = "💧", ["Cold Start"] = "🏎️", ["Dual Tone"] = "🌗", ["Shockwave"] = "📡",
        ["Typing Heat"] = "🌡️", ["Key Heatmap"] = "🗺️", ["Chameleon"] = "🦎", ["Center Burst"] = "💥", ["Morse Code"] = "📶",
        ["Newton's Cradle"] = "🎱", ["Orbit"] = "🪐", ["Beat Sequencer"] = "🥁", ["Charge Up"] = "🔋", ["Echo Chamber"] = "🔁",
        ["Shell Game"] = "🥤", ["Metronomes"] = "⏱️", ["Chaos Pendulum"] = "🪝", ["Crosstalk"] = "💬", ["Popcorn"] = "🍿",
        ["Solar Duel"] = "☀️", ["Toxin Strand"] = "🧬", ["Maelstrom"] = "🌊", ["Ascension"] = "👑", ["Rebirth"] = "🔥",
    };

    public static string Effect(string name, bool custom = false) =>
        custom ? CustomEffectIcon : (Effects.TryGetValue(name, out var e) ? e : "✨");

    private static readonly Dictionary<string, string> NewPresetIcons = new()
    {
        ["retro lava"] = "🫧", ["broken glass"] = "💎", ["storm chaser"] = "⛈️", ["midnight ink"] = "💧",
        ["supercar"] = "🏎️", ["yin & yang"] = "☯️", ["anaglyph"] = "👓", ["big bang"] = "💥",
        ["omen signal"] = "📶", ["royal velvet"] = "👑", ["white hot"] = "🔥", ["showtime"] = "🎴", ["sonar ping"] = "📡",
        ["speed demon"] = "🏎️", ["daylight"] = "🌤️",
        ["bass drop"] = "🎧", ["phantom eclipse"] = "🌘", ["dimension rift"] = "🌀", ["dragon's breath"] = "🐉", ["zone hunter"] = "🎯",
        ["twin suns"] = "☀️", ["venom helix"] = "🧬", ["leviathan's wake"] = "🌊", ["celestial throne"] = "👑", ["phoenix ascendant"] = "🔥",
    };

    private static readonly (string[] Keys, string Icon)[] ProfileRules =
    {
        (new[] { "apex", "vanguard" }, "🛡️"), (new[] { "sakura", "blossom" }, "🌸"), (new[] { "quantum", "prism" }, "🔮"),
        (new[] { "crimson", "omen" }, "💎"), (new[] { "cyberpunk" }, "🌆"), (new[] { "tokyo" }, "🗼"),
        (new[] { "abyssal", "trench", "ocean" }, "🦑"), (new[] { "inferno", "forge" }, "🌋"),
        (new[] { "glacial", "tundra", "ice", "frost" }, "❄️"), (new[] { "acid", "wasteland", "toxic", "biohazard" }, "☣️"),
        (new[] { "synthwave", "1984", "sunset", "vaporwave" }, "🌇"), (new[] { "horizon", "event" }, "🕳️"),
        (new[] { "bioluminescence" }, "🌿"), (new[] { "blood moon", "blood" }, "🌑"), (new[] { "chrome", "symphony" }, "🎼"),
        (new[] { "ghost", "recon" }, "🎯"), (new[] { "hyperdrive", "jump", "space" }, "🚀"), (new[] { "valkyrie" }, "⚔️"),
        (new[] { "solar", "corona" }, "☀️"), (new[] { "deep space" }, "🚀"), (new[] { "reactive", "typing", "ripple" }, "⌨️"),
        (new[] { "strobe", "emergency" }, "🚨"), (new[] { "rainbow", "spectrum" }, "🌈"), (new[] { "stealth", "off", "dark" }, "🌑"),
    };

    public static string Profile(string name)
    {
        var n = (name ?? "").ToLowerInvariant();
        if (NewPresetIcons.TryGetValue(n, out var icon)) return icon;
        foreach (var (keys, ic) in ProfileRules)
            foreach (var k in keys)
                if (n.Contains(k)) return ic;
        return "🎨";
    }
}
