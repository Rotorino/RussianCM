using Robust.Client.Graphics;
using Robust.Shared.Graphics;

namespace Content.Client.CMU14.Lighting;

internal sealed partial class CinematicContactRenderer
{
    // Page zero is owned by CinematicViewportResources. Grow without replacing
    // it so a busy doorway never forces us to redraw every stationary sprite.
    private bool[] _dirtyPages = new bool[1];
    internal long ExtraBytes => (long) ExtraPageCount * AtlasSize.X * AtlasSize.Y * 4;
    internal static int RequiredPages(int count) => count <= 0 ? 1 : 1 + (count - 1) / PageSize;

    private Texture AtlasFor(int slot) =>
        slot < PageSize ? _atlas : _extraPages[slot / PageSize - 1].Texture;

    private void EnsurePages()
    {
        var need = RequiredPages(_casters.Count);
        var current = ExtraPageCount + 1;
        // Keep capacity across short pans. When demand stays low, re-home
        // survivors from retired pages on the next AssignCells pass.
        if (need >= current)
            _lowWaterFrames = 0;
        else if (++_lowWaterFrames < 180)
            return;
        if (need == current)
            return;

        var capacity = need * PageSize;
        for (var i = capacity; i < _cells.Length; i++)
        {
            if (_cells[i].Owner != default)
                _owners.Remove(_cells[i].Owner);
        }
        while (ExtraPageCount >= need)
        {
            _extraPages[^1].Dispose();
            _extraPages.RemoveAt(ExtraPageCount - 1);
        }

        var old = _cells.Length;
        Array.Resize(ref _cells, capacity);
        Array.Resize(ref _slots, capacity);
        Array.Resize(ref _prepared, capacity);
        Array.Resize(ref _dirtyPages, need);
        for (var i = old; i < capacity; i++)
            _cells[i] = new AtlasCell(_lights.Length - 1);
        var bindings = capacity * _lights.Length;
        if (bindings > _bindings.Length)
        {
            Array.Resize(ref _bindings, bindings);
            Array.Resize(ref _solidBindings, bindings);
            Array.Resize(ref _boundParts, bindings * PartMin.Length);
        }

        while (ExtraPageCount + 1 < need)
        {
            var target = CinematicViewportResources.Allocate(_clyde, AtlasSize, "silhouettes-extra",
                RenderTargetColorFormat.Rgba8, filter: true);
            _extraPages.Add(target);
            _dirtyPages[ExtraPageCount] = true;
        }
        if (capacity < old)
            _batches.Clear();
        // Binding equality alone cannot detect a disposed/replaced texture.
        if (capacity < old)
            Array.Clear(_bindings, bindings, _bindings.Length - bindings);
        _lowWaterFrames = 0;
    }

    private void RenderPages(IRenderTexture atlas)
    {
        for (_page = 0; _page <= ExtraPageCount; _page++)
        {
            if (!_reset && !_dirtyPages[_page])
                continue;
            var target = _page == 0 ? atlas : _extraPages[_page - 1];
            _frame.Render(target, _drawAtlas, _reset ? CinematicRenderContext.ClearColor : null);
            _dirtyPages[_page] = false;
        }
    }

    internal void DisposePages()
    {
        foreach (var page in _extraPages)
            page.Dispose();
        _extraPages.Clear();
        _lowWaterFrames = 0;
        if (_cells.Length > PageSize)
        {
            Array.Resize(ref _cells, PageSize);
            Array.Resize(ref _dirtyPages, 1);
        }
    }
}
