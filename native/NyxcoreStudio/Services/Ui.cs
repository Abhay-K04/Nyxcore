using System;
using System.Collections.Generic;
using Microsoft.UI;
using Microsoft.UI.Text;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Windows.Foundation;
using Windows.UI;
using Windows.UI.Text;

namespace Nyxcore.Studio.Services;

/// <summary>Theme lookups and small builders shared by the screens.</summary>
public static class Ui
{
    public static Brush Res(string key) => (Brush)Application.Current.Resources[key];
    public static FontFamily Font(string key) => (FontFamily)Application.Current.Resources[key];
    public static Style Style(string key) => (Style)Application.Current.Resources[key];

    public static Color Rgb(int r, int g, int b, byte a = 255) =>
        ColorHelper.FromArgb(a, (byte)Math.Clamp(r, 0, 255), (byte)Math.Clamp(g, 0, 255), (byte)Math.Clamp(b, 0, 255));

    public static Color Rgb(int[] c, byte a = 255) => Rgb(c[0], c[1], c[2], a);

    public static Color Hex(string hex)
    {
        hex = hex.TrimStart('#');
        byte a = 255;
        if (hex.Length == 8) { a = Convert.ToByte(hex[..2], 16); hex = hex[2..]; }
        return ColorHelper.FromArgb(a, Convert.ToByte(hex[..2], 16), Convert.ToByte(hex.Substring(2, 2), 16), Convert.ToByte(hex.Substring(4, 2), 16));
    }

    public static SolidColorBrush Solid(string hex) => new(Hex(hex));
    public static SolidColorBrush Solid(int[] rgb, byte a = 255) => new(Rgb(rgb, a));

    public static string ToHex(int[] c) => $"#{c[0]:X2}{c[1]:X2}{c[2]:X2}";

    public static int[]? ParseHex(string? value)
    {
        var v = (value ?? "").Trim();
        if (!v.StartsWith('#')) v = "#" + v;
        if (v.Length == 4) v = "#" + string.Concat(v[1], v[1], v[2], v[2], v[3], v[3]);
        if (v.Length != 7) return null;
        try
        {
            return new[] { Convert.ToInt32(v.Substring(1, 2), 16), Convert.ToInt32(v.Substring(3, 2), 16), Convert.ToInt32(v.Substring(5, 2), 16) };
        }
        catch { return null; }
    }

    /// <summary>Horizontal gradient through the colours, evenly spread (like gradientOf() on the page).</summary>
    public static Brush Gradient(IList<int[]> colors)
    {
        if (colors.Count == 0) return Res("NxSurface3");
        if (colors.Count == 1) return Solid(colors[0]);
        var g = new LinearGradientBrush { StartPoint = new Point(0, 0.5), EndPoint = new Point(1, 0.5) };
        for (int i = 0; i < colors.Count; i++)
            g.GradientStops.Add(new GradientStop { Color = Rgb(colors[i]), Offset = (double)i / (colors.Count - 1) });
        return g;
    }

    /// <summary>Four hard colour stripes (palette chips).</summary>
    public static Brush Stripes(IList<int[]> colors)
    {
        var g = new LinearGradientBrush { StartPoint = new Point(0, 0.5), EndPoint = new Point(1, 0.5) };
        for (int i = 0; i < colors.Count; i++)
        {
            var c = Rgb(colors[i]);
            g.GradientStops.Add(new GradientStop { Color = c, Offset = (double)i / colors.Count });
            g.GradientStops.Add(new GradientStop { Color = c, Offset = (double)(i + 1) / colors.Count });
        }
        return g;
    }

    public static TextBlock Text(string text, double size = 13, string fg = "NxText", FontWeight? weight = null)
    {
        return new TextBlock
        {
            Text = text,
            FontSize = size,
            Foreground = Res(fg),
            FontWeight = weight ?? FontWeights.Normal,
            TextTrimming = TextTrimming.CharacterEllipsis,
            TextWrapping = TextWrapping.NoWrap,
        };
    }

    public static TextBlock Emoji(string emoji, double size)
    {
        return new TextBlock
        {
            Text = emoji,
            FontSize = size,
            FontFamily = Font("NxFontEmoji"),
            IsColorFontEnabled = true,
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center,
            TextLineBounds = TextLineBounds.Tight,
        };
    }

    public static readonly FontWeight SemiBold = FontWeights.SemiBold;
    public static readonly FontWeight Bold = FontWeights.Bold;

    /// <summary>Icon + label content for a button; the icon follows the button's text colour.</summary>
    public static StackPanel IconLabel(Control owner, string icon, string? label, double iconSize = 16, double gap = 8)
    {
        var sp = new StackPanel { Orientation = Orientation.Horizontal, Spacing = gap, VerticalAlignment = VerticalAlignment.Center };
        sp.Children.Add(Icons.Bind(icon, iconSize, owner));
        if (label != null) sp.Children.Add(new TextBlock { Text = label, VerticalAlignment = VerticalAlignment.Center });
        // Screen readers (and UI automation) name a button by its text; with an icon in front it would have none.
        if (label != null && string.IsNullOrEmpty(Microsoft.UI.Xaml.Automation.AutomationProperties.GetName(owner)))
            Microsoft.UI.Xaml.Automation.AutomationProperties.SetName(owner, label);
        return sp;
    }

    /// <summary>Cyan border around a field while the input inside it has focus (CSS :focus-within).</summary>
    public static void FocusRing(Border field, Control input)
    {
        if (input is TextBox tb) Seamless(tb);
        var normal = field.BorderBrush;
        input.GotFocus += (_, _) => field.BorderBrush = Res("NxAccent");
        input.LostFocus += (_, _) => field.BorderBrush = normal;
    }

    private static readonly string[] TextBoxChromeKeys =
    {
        "TextControlBackground", "TextControlBackgroundPointerOver", "TextControlBackgroundFocused", "TextControlBackgroundDisabled",
        "TextControlBorderBrush", "TextControlBorderBrushPointerOver", "TextControlBorderBrushFocused", "TextControlBorderBrushDisabled",
    };

    /// <summary>Make a text box draw no box of its own in any state (rest, hover, focus), so it blends
    /// into the NxField around it. App-level theme overrides don't reach every visual state, so the
    /// brushes are also set on the control itself (WinUI lightweight styling).</summary>
    public static void Seamless(TextBox tb)
    {
        var clear = new SolidColorBrush(Colors.Transparent);
        foreach (var key in TextBoxChromeKeys) tb.Resources[key] = clear;
        tb.Resources["TextControlBorderThemeThicknessFocused"] = new Thickness(0);
        tb.Background = clear;
        tb.BorderBrush = clear;
        tb.BorderThickness = new Thickness(0);
    }

    // ------------------------------------------------------------------ HSV

    public static int[] HsvToRgb(double h, double s, double v)
    {
        h = ((h % 360) + 360) % 360;
        double c = v * s, x = c * (1 - Math.Abs((h / 60) % 2 - 1)), m = v - c;
        double r, g, b;
        if (h < 60) { r = c; g = x; b = 0; }
        else if (h < 120) { r = x; g = c; b = 0; }
        else if (h < 180) { r = 0; g = c; b = x; }
        else if (h < 240) { r = 0; g = x; b = c; }
        else if (h < 300) { r = x; g = 0; b = c; }
        else { r = c; g = 0; b = x; }
        return new[] { (int)Math.Round((r + m) * 255), (int)Math.Round((g + m) * 255), (int)Math.Round((b + m) * 255) };
    }

    public static (double H, double S, double V) RgbToHsv(int ri, int gi, int bi)
    {
        double r = ri / 255.0, g = gi / 255.0, b = bi / 255.0;
        double max = Math.Max(r, Math.Max(g, b)), min = Math.Min(r, Math.Min(g, b)), d = max - min;
        double h = 0, s = max == 0 ? 0 : d / max;
        if (d > 0)
        {
            if (max == r) h = (g - b) / d + (g < b ? 6 : 0);
            else if (max == g) h = (b - r) / d + 2;
            else h = (r - g) / d + 4;
            h *= 60;
        }
        return (h, s, max);
    }
}
