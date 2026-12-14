using System;
using System.Runtime.InteropServices.WindowsRuntime;
using Microsoft.UI;
using Microsoft.UI.Input;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Media.Imaging;
using Microsoft.UI.Xaml.Shapes;
using Nyxcore.Studio.Services;
using Windows.System;

namespace Nyxcore.Studio.Controls;

/// <summary>
/// HSV colour wheel: hue around, saturation outwards, value from the Shade slider.
/// Drawn at the screen's pixel density; mouse, touch, pen and arrow keys (Shift for bigger steps).
/// </summary>
public sealed class ColorWheel : UserControl
{
    private readonly Image _image = new() { Stretch = Stretch.Fill };
    private readonly Ellipse _edge = new() { StrokeThickness = 1, IsHitTestVisible = false };
    private readonly Canvas _overlay = new() { IsHitTestVisible = false };
    private readonly Ellipse _handle = new() { Width = 18, Height = 18, StrokeThickness = 3, Stroke = new SolidColorBrush(Colors.White) };
    private readonly Ellipse _handleRing = new() { Width = 21, Height = 21, StrokeThickness = 1, Stroke = new SolidColorBrush(ColorHelper.FromArgb(115, 0, 0, 0)) };
    private readonly SolidColorBrush _handleFill = new(Colors.Red);
    private WriteableBitmap? _bitmap;
    private string _bitmapKey = "";
    private bool _dragging;

    public double Hue { get; private set; }
    public double Saturation { get; private set; } = 1;
    public double Value { get; private set; } = 1;

    /// <summary>Raised when the user picks a colour (not when it is set from code).</summary>
    public event Action<int, int, int>? ColorPicked;

    public ColorWheel()
    {
        IsTabStop = true;
        UseSystemFocusVisuals = true;
        _edge.Stroke = Ui.Res("NxBorderStrong");
        _handle.Fill = _handleFill;
        var root = new Grid { Background = new SolidColorBrush(Colors.Transparent) };
        root.Children.Add(_image);
        root.Children.Add(_edge);
        _overlay.Children.Add(_handleRing);
        _overlay.Children.Add(_handle);
        root.Children.Add(_overlay);
        Content = root;
        ProtectedCursor = InputSystemCursor.Create(InputSystemCursorShape.Cross);

        SizeChanged += (_, _) => Redraw();
        PointerPressed += (_, e) =>
        {
            _dragging = CapturePointer(e.Pointer);
            Focus(FocusState.Pointer);
            Pick(e);
            e.Handled = true;
        };
        PointerMoved += (_, e) => { if (_dragging) Pick(e); };
        PointerReleased += (_, e) => { _dragging = false; ReleasePointerCapture(e.Pointer); };
        PointerCaptureLost += (_, _) => _dragging = false;
        KeyDown += OnKey;
    }

    public int[] Rgb => Ui.HsvToRgb(Hue, Saturation, Value);

    public void SetValue(double v)
    {
        Value = Math.Clamp(v, 0, 1);
        Redraw();
        Emit();
    }

    public void SetColor(int r, int g, int b)
    {
        var (h, s, v) = Ui.RgbToHsv(r, g, b);
        if (s > 0.001) Hue = h;  // keep the hue for greys so the handle doesn't jump to red
        Saturation = s;
        Value = v;
        Redraw();
    }

    private void Emit()
    {
        var c = Rgb;
        ColorPicked?.Invoke(c[0], c[1], c[2]);
    }

    private void Pick(PointerRoutedEventArgs e)
    {
        var p = e.GetCurrentPoint(this).Position;
        double radius = ActualWidth / 2;
        double x = p.X - radius, y = p.Y - radius;
        double angle = Math.Atan2(y, x) * 180 / Math.PI;
        if (angle < 0) angle += 360;
        Hue = angle;
        Saturation = Math.Min(1, Math.Sqrt(x * x + y * y) / radius);
        Redraw();
        Emit();
    }

    private void OnKey(object sender, KeyRoutedEventArgs e)
    {
        bool big = Microsoft.UI.Input.InputKeyboardSource.GetKeyStateForCurrentThread(VirtualKey.Shift)
            .HasFlag(Windows.UI.Core.CoreVirtualKeyStates.Down);
        switch (e.Key)
        {
            case VirtualKey.Left: Hue = (Hue + 360 - (big ? 15 : 3)) % 360; break;
            case VirtualKey.Right: Hue = (Hue + (big ? 15 : 3)) % 360; break;
            case VirtualKey.Up: Saturation = Math.Min(1, Saturation + (big ? 0.1 : 0.02)); break;
            case VirtualKey.Down: Saturation = Math.Max(0, Saturation - (big ? 0.1 : 0.02)); break;
            default: return;
        }
        e.Handled = true;
        Redraw();
        Emit();
    }

    private void Redraw()
    {
        using var perfScope = Nyxcore.Studio.Services.Perf.Measure("WheelRedraw");
        double size = Math.Min(ActualWidth, ActualHeight);
        if (size <= 0) return;
        double scale = XamlRoot?.RasterizationScale ?? 1.0;
        int px = Math.Max(40, (int)Math.Round(size * scale));
        string key = $"{px}:{Value:F3}";
        if (key != _bitmapKey)
        {
            _bitmapKey = key;
            if (_bitmap == null || _bitmap.PixelWidth != px)
            {
                _bitmap = new WriteableBitmap(px, px);
                _base = RenderBase(px);
                _pixels = new byte[_base.Length];
                _image.Source = _bitmap;
            }
            Shade(_base!, _pixels!, Value);
            using (var stream = _bitmap.PixelBuffer.AsStream())
            {
                stream.Position = 0;
                stream.Write(_pixels!, 0, _pixels!.Length);
            }
            _bitmap.Invalidate();
        }
        _edge.Width = _edge.Height = size;

        double c = size / 2, radius = c - 1;
        double a = Hue * Math.PI / 180, d = Saturation * radius;
        double hx = c + Math.Cos(a) * d, hy = c + Math.Sin(a) * d;
        var rgb = Rgb;
        _handleFill.Color = Ui.Rgb(rgb);
        Canvas.SetLeft(_handle, hx - 9);
        Canvas.SetTop(_handle, hy - 9);
        Canvas.SetLeft(_handleRing, hx - 10.5);
        Canvas.SetTop(_handleRing, hy - 10.5);
    }

    private byte[]? _base, _pixels;

    /// <summary>The wheel at full value (BGRA, premultiplied). Computed once per size: the Shade slider only scales it.</summary>
    private static byte[] RenderBase(int size)
    {
        var data = new byte[size * size * 4];
        double c = size / 2.0, radius = c - 1;
        for (int y = 0; y < size; y++)
        {
            for (int x = 0; x < size; x++)
            {
                double dx = x + 0.5 - c, dy = y + 0.5 - c;
                double dist = Math.Sqrt(dx * dx + dy * dy);
                if (dist > radius + 1) continue;
                double angle = Math.Atan2(dy, dx) * 180 / Math.PI;
                if (angle < 0) angle += 360;
                var rgb = Ui.HsvToRgb(angle, Math.Min(1, dist / radius), 1);
                double alpha = dist <= radius ? 1 : radius + 1 - dist;
                int i = (y * size + x) * 4;
                data[i] = (byte)Math.Round(rgb[2] * alpha);
                data[i + 1] = (byte)Math.Round(rgb[1] * alpha);
                data[i + 2] = (byte)Math.Round(rgb[0] * alpha);
                data[i + 3] = (byte)Math.Round(255 * alpha);
            }
        }
        return data;
    }

    /// <summary>HSV value scales R, G and B linearly, so a shaded wheel is the full wheel times value.</summary>
    private static void Shade(byte[] src, byte[] dst, double value)
    {
        int v = (int)Math.Round(Math.Clamp(value, 0, 1) * 65536);
        for (int i = 0; i < src.Length; i += 4)
        {
            dst[i] = (byte)((src[i] * v + 32768) >> 16);
            dst[i + 1] = (byte)((src[i + 1] * v + 32768) >> 16);
            dst[i + 2] = (byte)((src[i + 2] * v + 32768) >> 16);
            dst[i + 3] = src[i + 3];
        }
    }
}
