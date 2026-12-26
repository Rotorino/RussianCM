using System.Linq;
using Content.Client.CMU14.ThreeD.Scene;
using Robust.Client.ResourceManagement;
using Robust.Shared.Profiling;
using Robust.Shared.Prototypes;
using Robust.Shared.Serialization.Markdown.Mapping;
using Robust.Shared.Serialization.Markdown.Sequence;
using Robust.Shared.Serialization.Markdown.Value;
using Robust.Shared.Utility;

namespace Content.Client.CMU14.ThreeD;

/// <summary>
/// Loads presentation-only prototypes when needed. The server and ordinary 2D clients
/// do not need to parse or retain model geometry, surfaces, or equipment poses.
/// </summary>
public sealed partial class CMU3DModelLibrary : IPostInjectInit
{
    [Dependency] private IPrototypeManager _prototypes = default!;
    [Dependency] private IResourceCache _resources = default!;

    // Source pixels belong to the active catalog. Views still own their GPU
    // textures and picking state independently.
    private CMU3DSceneSurfaces? _surfaces;
    private IEnumerator<int>? _surfaceSteps;

    internal CMU3DSceneSurfaces GetSurfaces()
    {
        if (!_world.Loaded)
            return CMU3DSceneSurfaces.Load(_prototypes, _resources);

        LoadSurfaces(sliced: false);
        return _surfaces!;
    }

    private bool LoadSurfaces(bool sliced)
    {
        if (_surfaces == null)
        {
            _surfaces = new CMU3DSceneSurfaces();
            _surfaceSteps = CMU3DSceneSurfaces.LoadSteps(_prototypes, _resources, _surfaces).GetEnumerator();
        }
        if (_surfaceSteps == null)
            return true;

        var timer = ProfSampler.StartNew();
        try
        {
            while (_surfaceSteps.MoveNext())
            {
                if (sliced && timer.Elapsed.TotalMilliseconds >= 12)
                    return false;
            }
        }
        catch
        {
            ClearSurfaces();
            throw;
        }
        _surfaceSteps.Dispose();
        _surfaceSteps = null;
        return true;
    }

    private void ClearSurfaces()
    {
        _surfaceSteps?.Dispose();
        _surfaceSteps = null;
        _surfaces = null;
    }

    private readonly Library _world = new(new ResPath("/ThreeD/Prototypes/World"));
    private readonly Library _equipment = new(new ResPath("/ThreeD/Prototypes/Equipment"));

    public void PostInject()
    {
        _prototypes.PrototypesReloaded += OnPrototypesReloaded;
    }

    public Lease AcquireWorld() => Acquire(false);

    public Lease AcquireWorkbench() => Acquire(true);

    internal Lease BeginWorld() => Acquire(false, deferred: true);

    private Lease Acquire(bool equipment, bool deferred = false)
    {
        _world.Users++;
        if (equipment)
            _equipment.Users++;
        var lease = new Lease(this, equipment);
        try
        {
            if (!deferred)
                lease.EnsureLoaded();
            return lease;
        }
        catch
        {
            lease.Dispose();
            throw;
        }
    }

    // Only the game thread may change the prototype manager. Yield between files for
    // first-person startup. Other consumers can finish the same queue synchronously.
    private bool Load(Library library, bool sliced = false)
    {
        if (library.Loaded)
            return true;

        var timer = ProfSampler.StartNew();
        if (library.Pending == null)
        {
            // The parallel directory loader contends on the engine's shared string table for
            // every new model ID, coordinate and texture path. Only keep one input document live.
            library.Pending = new Queue<ResPath>(_resources.ContentFindFiles(library.Directory)
                .Where(p => p.Extension == "yml" && !p.Filename.StartsWith('.'))
                .OrderBy(p => p.ToString(), StringComparer.Ordinal));
            library.Total = library.Pending.Count;
        }

        while (library.Pending.TryPeek(out var path))
        {
            using var reader = _resources.ContentFileReadText(path);
            // Keep partial definitions so cancellation or a failed open can also unload them.
            _prototypes.LoadFromStream(reader, overwrite: true, changed: library.Definitions);
            library.Pending.Dequeue();
            if (sliced && timer.Elapsed.TotalMilliseconds >= 12)
                return false;
        }
        if (library.Definitions.Count == 0)
            throw new InvalidOperationException($"No 3D definitions found at {library.Directory}.");

        // Resolve only this library; rebuilding all entity prototypes would stall gameplay.
        library.Pending = null;
        _prototypes.ReloadPrototypes(library.Definitions);
        library.Loaded = true;
        return true;
    }

    private void Release(bool equipment)
    {
        if (equipment && --_equipment.Users == 0)
            Unload(_equipment);
        if (--_world.Users == 0)
        {
            ClearSurfaces();
            Unload(_world);
        }
    }

    private void Unload(Library library)
    {
        library.Pending = null;
        if (library.Definitions.Count == 0)
            return;

        // RemoveString releases both prototype instances and their raw YAML mappings.
        // A small type/id manifest avoids reading the full geometry again to unload it.
        var manifest = new SequenceDataNode();
        foreach (var (kind, ids) in library.Definitions)
        {
            if (!_prototypes.TryGetKindFrom(kind, out var name))
                continue;
            foreach (var id in ids)
                manifest.Add(new MappingDataNode
                {
                    { "type", new ValueDataNode(name) },
                    { "id", new ValueDataNode(id) },
                });
        }
        _prototypes.RemoveString(manifest.ToString());
        var removed = library.Definitions;
        library.Definitions = [];
        library.Loaded = false;
        // Invalidate catalogs held by other 3D views without reloading ordinary entities.
        _prototypes.ReloadPrototypes(new(), removed);
    }

    private void OnPrototypesReloaded(PrototypesReloadedEventArgs args)
    {
        ClearSurfaces();
        if (args.Removed == null)
            return;

        Invalidate(_world);
        Invalidate(_equipment);
        return;

        void Invalidate(Library library)
        {
            // A reset clears unresolved mappings too, but only resolved IDs appear in Removed.
            library.Pending = null;
            foreach (var (kind, ids) in library.Definitions)
            {
                if (args.Removed.TryGetValue(kind, out var removed) && ids.Overlaps(removed))
                    library.Loaded = false;
            }
        }
    }

    private sealed class Library(ResPath directory)
    {
        public readonly ResPath Directory = directory;
        public Dictionary<Type, HashSet<string>> Definitions = [];
        public Queue<ResPath>? Pending;
        public int Total;
        public bool Loaded;
        public int Users;
    }

    /// <summary>A live view owns its library until it closes. The last owner releases the data.</summary>
    public sealed class Lease : IDisposable
    {
        private CMU3DModelLibrary? _owner;
        private readonly bool _equipment;

        internal Lease(CMU3DModelLibrary owner, bool equipment)
        {
            _owner = owner;
            _equipment = equipment;
        }

        private CMU3DModelLibrary Owner => _owner ??
            throw new InvalidOperationException("The 3D view has already released its model library.");

        internal bool AdvanceWorld(out bool textures, out int percent)
        {
            var owner = Owner;
            textures = owner.Load(owner._world, sliced: true);
            if (!textures)
            {
                percent = (owner._world.Total - owner._world.Pending!.Count) * 100 / owner._world.Total;
                return false;
            }

            var ready = owner.LoadSurfaces(sliced: true);
            percent = owner._surfaceSteps?.Current ?? 100;
            return ready;
        }

        public void EnsureLoaded()
        {
            var owner = Owner;
            owner.Load(owner._world);
            if (_equipment)
                owner.Load(owner._equipment);
        }

        public void Dispose()
        {
            var owner = _owner;
            _owner = null;
            owner?.Release(_equipment);
        }
    }
}
