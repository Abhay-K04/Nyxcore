using Microsoft.UI.Composition;
using Microsoft.UI.Xaml.Media;
using Windows.UI;

namespace Nyxcore.Studio.Controls;

/// <summary>
/// A solid colour brush whose colour changes go straight to the compositor. A XAML SolidColorBrush
/// colour change makes every element that uses it render again; this one only updates the GPU brush,
/// so one brush can be shared by many elements and animated every frame for almost nothing.
/// </summary>
public sealed class LiveColorBrush : XamlCompositionBrushBase
{
    private CompositionColorBrush? _brush;
    private Color _color;

    public Color Color
    {
        get => _color;
        set
        {
            if (_color == value) return;
            _color = value;
            if (_brush != null) _brush.Color = value;
            else FallbackColor = value;  // a dependency property: set only until the GPU brush exists
        }
    }

    protected override void OnConnected()
    {
        if (_brush != null) return;
        _brush = CompositionTarget.GetCompositorForCurrentThread().CreateColorBrush(_color);
        CompositionBrush = _brush;
    }

    protected override void OnDisconnected()
    {
        // Kept: the same brush is shared by many keys, and keys come and go with the layout.
    }
}
