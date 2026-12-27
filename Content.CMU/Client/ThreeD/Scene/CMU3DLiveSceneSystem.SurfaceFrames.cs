using System.Linq;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly Dictionary<EntityUid, (CMU3DModelPrototype Model, IReadOnlyList<CMU3DModelPart> Parts)> _pendingSurfaceFrames = [];
    private readonly Dictionary<EntityUid, SurfaceFrameBinding> _surfaceFrames = [];
    private readonly Dictionary<CMU3DModelPrototype, Dictionary<IReadOnlyList<CMU3DModelPart>, ushort[]>?> _surfaceFrameCache = [];

    private Dictionary<IReadOnlyList<CMU3DModelPart>, ushort[]>? SurfaceFrames(CMU3DModelPrototype model)
    {
        if (_surfaceFrameCache.TryGetValue(model, out var cached))
            return cached;
        var frames = model.SpriteStates.Values.First().Frames;
        var basis = frames[0].Parts;
        var result = new Dictionary<IReadOnlyList<CMU3DModelPart>, ushort[]>();
        foreach (var frame in frames)
        {
            if (frame.Parts.Count != basis.Count)
                return _surfaceFrameCache[model] = null;
            var surfaces = new ushort[basis.Count];
            for (var i = 0; i < basis.Count; i++)
            {
                var a = basis[i];
                var b = frame.Parts[i];
                if (a.Min != b.Min || a.Max != b.Max || a.Shape != b.Shape || a.Color != b.Color ||
                    a.Pitch != b.Pitch || a.Yaw != b.Yaw || a.Unshaded != b.Unshaded ||
                    a.SurfaceAxis != b.SurfaceAxis || a.SurfaceFlipU != b.SurfaceFlipU ||
                    a.OmitWhenConnected != b.OmitWhenConnected || a.Surface.HasValue != b.Surface.HasValue)
                    return _surfaceFrameCache[model] = null;
                if (b.Surface is { } id)
                    surfaces[i] = _prototypes.Index(id).AtlasIndex;
            }
            result[frame.Parts] = surfaces;
        }
        return _surfaceFrameCache[model] = result;
    }

    private void BindSurfaceFrames(CMU3DSceneControl view)
    {
        _surfaceFrames.Clear();
        foreach (var (uid, pose) in _pendingSurfaceFrames)
        {
            var frames = SurfaceFrames(pose.Model);
            if (frames != null && frames.TryGetValue(pose.Parts, out var current))
                _surfaceFrames.Add(uid, new SurfaceFrameBinding(pose.Model, frames, current));
        }
        if (_surfaceFrames.Count != 0)
            view.BindSurfaceFrameSlots(_surfaceFrames);
    }

    private void UpdateSurfaceFrames()
    {
        if (_firstPersonView is not { } view)
            return;
        foreach (var (uid, binding) in _surfaceFrames)
        {
            if (!binding.Admitted || !TryComp(uid, out SpriteComponent? sprite) ||
                !TrySpriteParts(sprite, binding.Model, out var parts, out _) ||
                !binding.Frames.TryGetValue(parts, out var next) || ReferenceEquals(next, binding.Current))
                continue;
            view.SetFrameSurfaces(binding, next);
        }
    }
}

internal sealed class SurfaceFrameBinding(CMU3DModelPrototype model,
    Dictionary<IReadOnlyList<CMU3DModelPart>, ushort[]> frames, ushort[] current)
{
    internal readonly CMU3DModelPrototype Model = model;
    internal readonly Dictionary<IReadOnlyList<CMU3DModelPart>, ushort[]> Frames = frames;
    internal ushort[] Current = current;
    internal readonly List<int> SnapshotSlots = [];
    internal readonly List<int> EncodedSlots = [];
    internal bool Admitted;
}

public sealed partial class CMU3DSceneControl
{
    private readonly SortedSet<int> _changedBoxRows = [];

    internal void BindSurfaceFrameSlots(Dictionary<EntityUid, SurfaceFrameBinding> bindings)
    {
        for (var i = 0; i < _snapshot.Count; i++)
            if (_snapshot[i].Source is { } source && bindings.TryGetValue(source, out var binding))
                binding.SnapshotSlots.Add(i);
        for (var i = 0; i < _encoding.Boxes.Count; i++)
            if (_encoding.Boxes[i].Source is { } source && bindings.TryGetValue(source, out var binding))
                binding.EncodedSlots.Add(i);
        foreach (var binding in bindings.Values)
        {
            var current = binding.Current;
            if (binding.SnapshotSlots.Count != current.Length || binding.EncodedSlots.Count != current.Length)
                continue;
            // Both snapshots retain the source's part order. A support or cutaway may have
            // changed the assembly; leave that entity on the regular scene refresh path.
            binding.Admitted = true;
            for (var i = 0; i < current.Length; i++)
            {
                if (_snapshot[binding.SnapshotSlots[i]].SurfaceIndex == current[i] &&
                    _encoding.Boxes[binding.EncodedSlots[i]].SurfaceIndex == current[i])
                    continue;
                binding.Admitted = false;
                break;
            }
        }
    }

    internal void SetFrameSurfaces(SurfaceFrameBinding binding, ushort[] next)
    {
        for (var i = 0; i < next.Length; i++)
        {
            if (next[i] == binding.Current[i])
                continue;
            var slot = binding.SnapshotSlots[i];
            _snapshot[slot] = _snapshot[slot] with { SurfaceIndex = next[i] };
            var row = _encoding.SetFrameSurface(binding.EncodedSlots[i], next[i]);
            _changedBoxRows.Add(row);
            _redraw = true;
        }
        binding.Current = next;
    }
}
