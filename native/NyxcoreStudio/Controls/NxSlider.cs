using System;
using Microsoft.UI.Input;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Shapes;
using Nyxcore.Studio.Services;
using Windows.System;

namespace Nyxcore.Studio.Controls;

/// <summary>
/// The Studio's range slider: 6px rounded track filled in cyan up to the value, 16px white thumb
/// with a soft cyan ring. Mouse, touch, pen and arrow keys. Set TrackBrush for a gradient track
/// (the colour wheel's Shade slider).
/// </summary>
public sealed class NxSlider : Grid
{
    private readonly Border _track = new() { Height = 6, CornerRadius = new CornerRadius(3), VerticalAlignment = VerticalAlignment.Center };
    private readonly Border _fill = new() { Height = 6, CornerRadius = new CornerRadius(3), HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Center };
    private readonly Ellipse _ring = new() { Width = 24, Height = 24, HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Center, IsHitTestVisible = false };
    private readonly Ellipse _thumb = new() { Width = 16, Height = 16, HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Center, IsHitTestVisible = false };
    private readonly Control _focus = new ContentControl { IsTabStop = true, UseSystemFocusVisuals = true };
    private bool _dragging;
    private double _value;

    public double Minimum { get; set; }
    public double Maximum { get; set; } = 1;
    public double Step { get; set; } = 0.01;
    public double LargeStep { get; set; } = 0.1;

    public event Action<double>? ValueChanged;

    public double Value
    {
        get => _value;
        set { _value = Math.Clamp(value, Minimum, Maximum); Layout(); }
    }

    /// <summary>Locked sliders ignore pointer input and drop out of the Tab order.</summary>
    public bool Locked
    {
        get => !IsHitTestVisible;
        set { IsHitTestVisible = !value; _focus.IsTabStop = !value; }
    }

    public Brush? TrackBrush
    {
        set
        {
            _track.Background = value ?? Ui.Res("NxSurface3");
            _track.BorderBrush = value == null ? null : Ui.Res("NxBorderStrong");
            _track.BorderThickness = new Thickness(value == null ? 0 : 1);
            _fill.Visibility = value == null ? Visibility.Visible : Visibility.Collapsed;
        }
    }

    public NxSlider()
    {
        Height = 20;
        Background = new SolidColorBrush(Microsoft.UI.Colors.Transparent);
        _track.Background = Ui.Res("NxSurface3");
        _fill.Background = Ui.Res("NxAccent");
        _ring.Fill = new SolidColorBrush(Ui.Hex("#2E2DD4EE"));
        _thumb.Fill = new SolidColorBrush(Microsoft.UI.Colors.White);
        _focus.HorizontalAlignment = HorizontalAlignment.Stretch;
        _focus.VerticalAlignment = VerticalAlignment.Stretch;
        Children.Add(_focus);
        Children.Add(_track);
        Children.Add(_fill);
        Children.Add(_ring);
        Children.Add(_thumb);
        IsTabStop = false;

        SizeChanged += (_, _) => Layout();
        PointerPressed += OnPointerPressed;
        PointerMoved += OnPointerMoved;
        PointerReleased += (_, e) => { _dragging = false; ReleasePointerCapture(e.Pointer); };
        PointerCaptureLost += (_, _) => _dragging = false;
        PointerEntered += (_, _) => { _ring.Width = _ring.Height = 28; Layout(); };
        PointerExited += (_, _) => { _ring.Width = _ring.Height = 24; Layout(); };
        _focus.KeyDown += OnKeyDown;
        ProtectedCursor = InputSystemCursor.Create(InputSystemCursorShape.Hand);
    }

    private void Layout()
    {
        double w = ActualWidth;
        if (w <= 0) return;
        double usable = Math.Max(0, w - 16);
        double pct = Maximum > Minimum ? (_value - Minimum) / (Maximum - Minimum) : 0;
        double x = pct * usable;
        _fill.Width = Math.Max(0, x + 8);
        _thumb.Margin = new Thickness(x, 0, 0, 0);
        _ring.Margin = new Thickness(x + 8 - _ring.Width / 2, 0, 0, 0);
    }

    private void SetFromX(double px)
    {
        double usable = Math.Max(1, ActualWidth - 16);
        double pct = Math.Clamp((px - 8) / usable, 0, 1);
        double raw = Minimum + pct * (Maximum - Minimum);
        double snapped = Math.Round(raw / Step) * Step;
        Commit(snapped);
    }

    private void Commit(double v)
    {
        v = Math.Clamp(Math.Round(v, 4), Minimum, Maximum);
        if (Math.Abs(v - _value) < 1e-9) return;
        _value = v;
        Layout();
        ValueChanged?.Invoke(v);
    }

    private void OnPointerPressed(object sender, PointerRoutedEventArgs e)
    {
        _dragging = CapturePointer(e.Pointer);
        _focus.Focus(FocusState.Pointer);
        SetFromX(e.GetCurrentPoint(this).Position.X);
        e.Handled = true;
    }

    private void OnPointerMoved(object sender, PointerRoutedEventArgs e)
    {
        if (_dragging) SetFromX(e.GetCurrentPoint(this).Position.X);
    }

    private void OnKeyDown(object sender, KeyRoutedEventArgs e)
    {
        double? next = e.Key switch
        {
            VirtualKey.Left or VirtualKey.Down => _value - Step,
            VirtualKey.Right or VirtualKey.Up => _value + Step,
            VirtualKey.PageDown => _value - LargeStep,
            VirtualKey.PageUp => _value + LargeStep,
            VirtualKey.Home => Minimum,
            VirtualKey.End => Maximum,
            _ => null,
        };
        if (next is double v)
        {
            Commit(v);
            e.Handled = true;
        }
    }
}
