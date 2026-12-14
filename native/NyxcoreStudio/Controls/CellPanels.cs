using System;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Windows.Foundation;

namespace Nyxcore.Studio.Controls;

/// <summary>
/// Fixed grid of Columns x Rows equal cells that fills its space (CSS grid with 1fr rows),
/// or, with RowHeight set, rows of that height that grow downwards (for scrolling).
/// </summary>
public sealed class UniformCellPanel : Panel
{
    public int Columns { get; set; } = 4;
    public int Rows { get; set; } = 1;
    public double Spacing { get; set; } = 6;
    public double RowHeight { get; set; } = double.NaN;

    private (double W, double H) Cell(Size size)
    {
        int cols = Math.Max(1, Columns);
        int rows = Math.Max(1, double.IsNaN(RowHeight) ? Rows : (int)Math.Ceiling(Children.Count / (double)cols));
        double w = (size.Width - Spacing * (cols - 1)) / cols;
        double h = double.IsNaN(RowHeight)
            ? (double.IsInfinity(size.Height) ? 52 : (size.Height - Spacing * (rows - 1)) / rows)
            : RowHeight;
        return (Math.Max(0, w), Math.Max(0, h));
    }

    protected override Size MeasureOverride(Size available)
    {
        var (w, h) = Cell(available);
        foreach (var c in Children) c.Measure(new Size(w, h));
        int cols = Math.Max(1, Columns);
        int rows = (int)Math.Ceiling(Children.Count / (double)cols);
        double height = double.IsNaN(RowHeight)
            ? (double.IsInfinity(available.Height) ? rows * (h + Spacing) : available.Height)
            : Math.Max(0, rows * RowHeight + (rows - 1) * Spacing);
        return new Size(double.IsInfinity(available.Width) ? 0 : available.Width, height);
    }

    protected override Size ArrangeOverride(Size final)
    {
        var (w, h) = Cell(final);
        int cols = Math.Max(1, Columns);
        for (int i = 0; i < Children.Count; i++)
        {
            int r = i / cols, c = i % cols;
            Children[i].Arrange(new Rect(c * (w + Spacing), r * (h + Spacing), w, h));
        }
        return final;
    }
}

/// <summary>
/// CSS "repeat(auto-fill, minmax(MinItemWidth, 1fr))": as many equal columns as fit, rows as tall
/// as their tallest item (at least MinRowHeight).
/// </summary>
public sealed class FlowGridPanel : Panel
{
    public double MinItemWidth { get; set; } = 232;
    public double Spacing { get; set; } = 10;
    public double MinRowHeight { get; set; } = 92;

    private int Cols(double width) => Math.Max(1, (int)Math.Floor((width + Spacing) / (MinItemWidth + Spacing)));

    protected override Size MeasureOverride(Size available)
    {
        double width = double.IsInfinity(available.Width) ? MinItemWidth : available.Width;
        int cols = Cols(width);
        double w = (width - Spacing * (cols - 1)) / cols;
        double total = 0;
        for (int i = 0; i < Children.Count; i += cols)
        {
            double rowH = MinRowHeight;
            for (int j = i; j < Math.Min(i + cols, Children.Count); j++)
            {
                Children[j].Measure(new Size(w, double.PositiveInfinity));
                rowH = Math.Max(rowH, Children[j].DesiredSize.Height);
            }
            total += rowH + (i > 0 ? Spacing : 0);
        }
        return new Size(width, total);
    }

    protected override Size ArrangeOverride(Size final)
    {
        int cols = Cols(final.Width);
        double w = (final.Width - Spacing * (cols - 1)) / cols;
        double y = 0;
        for (int i = 0; i < Children.Count; i += cols)
        {
            double rowH = MinRowHeight;
            for (int j = i; j < Math.Min(i + cols, Children.Count); j++)
                rowH = Math.Max(rowH, Children[j].DesiredSize.Height);
            for (int j = i; j < Math.Min(i + cols, Children.Count); j++)
                Children[j].Arrange(new Rect((j - i) * (w + Spacing), y, w, rowH));
            y += rowH + Spacing;
        }
        return final;
    }
}
