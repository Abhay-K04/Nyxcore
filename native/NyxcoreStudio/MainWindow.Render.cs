using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.UI.Dispatching;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace Nyxcore.Studio;

/// <summary>
/// Keeps the card grids cheap to refresh:
///  * Rebuild requests are coalesced: a click that changes the effect, the profile and the lists asks for
///    several renders, and they run once, right after the handler, instead of three to five times.
///  * Cards are reused: each card is keyed by everything it shows, so a refresh only builds the cards
///    whose content changed (usually the one that became active and the one that stopped being active)
///    and leaves the panel untouched when nothing changed.
/// </summary>
public sealed partial class MainWindow
{
    [Flags]
    private enum Pending { None = 0, Profiles = 1, Library = 2 }

    private Pending _pending;
    private bool _renderQueued;

    /// <summary>Render the Studio profiles (and the Library, if it is showing) once, after the current handler.</summary>
    private void RenderProfilesList() => QueueRender(Pending.Profiles | Pending.Library);

    /// <summary>Called whenever the effect or the profiles change.</summary>
    private void LibraryRefresh() => QueueRender(Pending.Library);

    private void QueueRender(Pending what)
    {
        _pending |= what;
        if (_renderQueued) return;
        _renderQueued = true;
        _ui.TryEnqueue(DispatcherQueuePriority.Normal, FlushRenders);
    }

    private void FlushRenders()
    {
        _renderQueued = false;
        var what = _pending;
        _pending = Pending.None;
        if (what.HasFlag(Pending.Profiles)) RenderProfilesListNow();
        if (what.HasFlag(Pending.Library) && _view == "library" && _libLoaded) RenderLibrary();
    }

    /// <summary>
    /// Make panel.Children the cards for these keys, in order, building only the keys not in the cache.
    /// Cards no longer shown are dropped from the cache.
    /// </summary>
    private static void Reconcile(Panel panel, Dictionary<string, FrameworkElement> cache,
        IReadOnlyList<(string Key, Func<FrameworkElement> Build)> items)
    {
        var desired = new List<FrameworkElement>(items.Count);
        var used = new Dictionary<string, FrameworkElement>(items.Count);
        foreach (var (key, build) in items)
        {
            if (used.ContainsKey(key)) continue;  // duplicate key: show it once
            if (!cache.TryGetValue(key, out var el)) el = build();
            used[key] = el;
            desired.Add(el);
        }
        cache.Clear();
        foreach (var kv in used) cache[kv.Key] = kv.Value;

        var children = panel.Children;
        if (children.Count == desired.Count)
        {
            bool same = true;
            for (int i = 0; i < desired.Count && same; i++) same = ReferenceEquals(children[i], desired[i]);
            if (same) return;

            // Same length and only new cards in some places (e.g. the active card changed): swap those in.
            var current = new HashSet<UIElement>(children);
            bool onlyNew = true;
            for (int i = 0; i < desired.Count && onlyNew; i++)
                if (!ReferenceEquals(children[i], desired[i]) && current.Contains(desired[i])) onlyNew = false;
            if (onlyNew)
            {
                for (int i = 0; i < desired.Count; i++)
                    if (!ReferenceEquals(children[i], desired[i])) children[i] = desired[i];
                return;
            }
        }
        children.Clear();
        foreach (var el in desired) children.Add(el);
    }

    private static string ColorsKey(IEnumerable<int[]> colors) =>
        string.Join(",", colors.Select(c => c.Length >= 3 ? $"{c[0]}.{c[1]}.{c[2]}" : ""));
}
