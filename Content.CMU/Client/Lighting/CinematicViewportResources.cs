using Content.Client.CMU14.Lighting.Configuration;
using Robust.Client.Graphics;
using Robust.Client.ResourceManagement;
using Robust.Shared.Configuration;
using Robust.Shared.Graphics;
using Robust.Shared.Log;
using Robust.Shared.Map;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.Lighting;

/// <summary>Viewport-local HDR fields. All lighting overlays share one owner and one occlusion cache.</summary>
internal sealed class CinematicViewportResources : IDisposable
{
    private static readonly ProtoId<ShaderPrototype> CompositeShader = "CMUCinematicComposite";
    private static readonly ProtoId<ShaderPrototype> SurfaceShader = "CMUCinematicSurfaceComposite";
    private static readonly ProtoId<ShaderPrototype> LightShader = "CMUCinematicLightComposite";
    private readonly IClyde _clyde;
    private readonly CinematicLightingQuality _quality;
    private Vector2i _size;
    private Vector2i _nativeLightSize;
    private MapId _map;
    public readonly CinematicRenderContext Frame;
    public readonly CinematicOcclusionRenderer Occlusion;
    public readonly CinematicBloomRenderer Bloom;
    public readonly CinematicMaterialRenderer? Material;
    public readonly CinematicWaterSurfaceRenderer? Water;
    public readonly CinematicContactRenderer? Contact;
    public readonly CinematicLightSpillRenderer? Spill;
    public readonly CinematicAtmosphereRenderer? Atmosphere;
    public readonly ShaderInstance Composite;
    public readonly ShaderInstance Diagnostic;
    public readonly ShaderInstance? SurfaceComposite;
    public readonly ShaderInstance? ContactComposite;
    public readonly ShaderInstance? DeckComposite;
    public readonly ShaderInstance? LightComposite;
    public readonly ShaderInstance? LightCopy;
    public IRenderTexture Blockers = default!;
    public IRenderTexture Emission = default!;
    public IRenderTexture OpticalSeeds = default!;
    public IRenderTexture[] Pyramid = Array.Empty<IRenderTexture>();
    public IRenderTexture? Materials;
    public IRenderTexture? Silhouettes;
    public IRenderTexture? Bodies;
    public IRenderTexture? Irradiance;
    public IRenderTexture? Reflections;
    public IRenderTexture? AtmosphereTarget;
    public IRenderTexture? Density;
    public IRenderTexture? NativeLightCopy;
    public bool SurfacePrepared;
    public bool AllocationFailed { get; private set; }
    private long _failedAt;
    internal bool CanRetry(long now) => AllocationFailed &&
        System.Diagnostics.Stopwatch.GetElapsedTime(_failedAt, now) >= TimeSpan.FromSeconds(10);
    public bool ContactsOnly => Frame.Sources.Count == 0 && Frame.Controls.View == CinematicDebugView.Final;
    private long _targetBytes;
    public long TargetBytes => _targetBytes + (Contact?.ExtraBytes ?? 0);
    public int TargetCount => (Contact?.ExtraPageCount ?? 0) + Pyramid.Length + (Blockers == null ? 0 : 1) + (Emission == null ? 0 : 1)
        + (OpticalSeeds == null ? 0 : 1) + (Irradiance == null ? 0 : 2) + (Materials == null ? 0 : 6);

    public CinematicViewportResources(IClyde clyde, IEntityManager entities, IPrototypeManager prototypes,
        IResourceCache textures, ITileDefinitionManager tiles, IConfigurationManager config,
        CinematicLightingQuality quality)
    {
        _clyde = clyde;
        _quality = quality;
        Frame = new CinematicRenderContext(prototypes, textures);
        Occlusion = new CinematicOcclusionRenderer(entities, prototypes, Frame);
        Bloom = new CinematicBloomRenderer(prototypes, Frame, Occlusion, quality);
        Composite = prototypes.Index(CompositeShader).InstanceUnique();
        Diagnostic = prototypes.Index<ShaderPrototype>("CMUCinematicDiagnostic").InstanceUnique();
        if (quality.Irradiance)
        {
            Spill = new CinematicLightSpillRenderer(prototypes, Frame, Occlusion, quality);
            LightComposite = prototypes.Index(LightShader).InstanceUnique();
            LightCopy = prototypes.Index<ShaderPrototype>("CMUCinematicLightCopy").InstanceUnique();
        }
        if (quality.SurfaceEffects)
        {
            Material = new CinematicMaterialRenderer(entities, prototypes, tiles, Frame);
            Water = new CinematicWaterSurfaceRenderer(entities, prototypes, Frame, Material);
            Material.Water = Water;
            Contact = new CinematicContactRenderer(clyde, entities, prototypes, Frame, Material, Occlusion, quality);
            Atmosphere = new CinematicAtmosphereRenderer(entities, config, prototypes, Frame, Material, Occlusion, quality);
            SurfaceComposite = prototypes.Index(SurfaceShader).InstanceUnique();
            var contact = prototypes.Index<ShaderPrototype>("CMUCinematicContactComposite");
            ContactComposite = contact.InstanceUnique();
            ContactComposite.SetParameter("deck", false);
            DeckComposite = contact.InstanceUnique();
            DeckComposite.SetParameter("deck", true);
        }
    }

    public bool EnsureSize(Vector2i size, MapId map, Vector2i? nativeLightSize = null)
    {
        if (AllocationFailed || size.X <= 0 || size.Y <= 0)
            return false;
        if (_map != map)
        {
            Occlusion.Clear();
            Material?.InvalidateMask();
            SurfacePrepared = false;
            _map = map;
        }
        var requestedLightSize = nativeLightSize ?? new Vector2i((size.X + 1) / 2, (size.Y + 1) / 2);
        if (_quality.Irradiance && (requestedLightSize.X <= 0 || requestedLightSize.Y <= 0))
            return false;
        if (_size == size && (!_quality.Irradiance || _nativeLightSize == requestedLightSize))
            return true;
        DisposeTargets();
        try
        {
            CreateTargets(size, requestedLightSize);
        }
        catch (TargetAllocationException e)
        {
            return DisableViewport(e);
        }
        // Publish the size only after every target, including bloom, is ready.
        _size = size;
        _nativeLightSize = requestedLightSize;
        return true;
    }

    private void CreateTargets(Vector2i size, Vector2i nativeLightSize)
    {
        Blockers = Create(size, "blockers", RenderTargetColorFormat.Rgba8);
        // Intrinsic RSI texels remain crisp with nearest sampling; a 2x/3x viewport does
        // not require a full-size HDR copy of each original pixel-art luminous element.
        Emission = Create(new Vector2i((size.X + 1) / 2, (size.Y + 1) / 2), "emission", filter: false);
        var reduced = new Vector2i(Math.Max(1, (size.X + _quality.ResolutionDivisor - 1) / _quality.ResolutionDivisor),
            Math.Max(1, (size.Y + _quality.ResolutionDivisor - 1) / _quality.ResolutionDivisor));
        // Two independent radiance fields, one target transition and one clear.
        OpticalSeeds = Create(new Vector2i(reduced.X * 2, reduced.Y), "optical-seeds");
        if (_quality.Irradiance)
        {
            Irradiance = Create(reduced, "irradiance");
            NativeLightCopy = Create(nativeLightSize, "native-light-copy");
        }
        if (_quality.SurfaceEffects)
        {
            Silhouettes = Create(Contact!.AtlasSize, "silhouettes", RenderTargetColorFormat.Rgba8);
            // R and B store the frontmost owner. Interpolation would invent neighbouring IDs.
            Bodies = Create(size, "bodies", RenderTargetColorFormat.Rgba8, filter: false);
            Materials = Create(reduced, "materials", RenderTargetColorFormat.Rgba8, filter: false);
            Reflections = Create(reduced, "reflections");
            AtmosphereTarget = Create(reduced, "atmosphere");
            // One filtered mask per viewport. R accumulates smoke, G holds exposure to weather.
            Density = Create(new Vector2i((size.X + 3) / 4, (size.Y + 3) / 4), "density");
        }
        Pyramid = new IRenderTexture[_quality.BloomLevels];
        for (var i = 0; i < Pyramid.Length; i++)
        {
            // High/Ultra: keep the last blur at the preceding resolution.
            // One more reduction makes single lamps expand into large bilinear squares.
            if (i > 0 && (i < Pyramid.Length - 1 || _quality.Level < 3))
                reduced = new Vector2i(Math.Max(1, (reduced.X + 1) / 2), Math.Max(1, (reduced.Y + 1) / 2));
            Pyramid[i] = Create(reduced, $"bloom-{i}");
        }
    }

    private IRenderTexture Create(Vector2i size, string label, RenderTargetColorFormat format = RenderTargetColorFormat.R11FG11FB10F,
        bool filter = true)
    {
        _targetBytes += (long) size.X * size.Y * (format == RenderTargetColorFormat.Rgba16F ? 8 : 4);
        return Allocate(_clyde, size, label, format, filter);
    }

    private sealed class TargetAllocationException(string label, Exception cause) : Exception(label, cause) { }

    // Only a graphics allocation failure triggers fallback. Logic errors in
    // material, shader and shadow processing must still be reported normally.
    internal static IRenderTexture Allocate(IClyde clyde, Vector2i size, string label,
        RenderTargetColorFormat format, bool filter)
    {
        try
        {
            return clyde.CreateRenderTarget(size, new RenderTargetFormatParameters(format, hasDepthStencil: false),
                new TextureSampleParameters { Filter = filter }, $"cmu-cinematic-{label}");
        }
        catch (Exception e)
        {
            throw new TargetAllocationException($"{label} ({size.X}x{size.Y})", e);
        }
    }

    public bool RenderContacts()
    {
        if (AllocationFailed)
            return false;
        try
        {
            // A crowded frame may require additional silhouette pages.
            Contact!.Render(Blockers, Silhouettes!, Bodies!);
            return true;
        }
        catch (TargetAllocationException e)
        {
            return DisableViewport(e);
        }
    }

    private bool DisableViewport(TargetAllocationException error)
    {
        AllocationFailed = true;
        _failedAt = System.Diagnostics.Stopwatch.GetTimestamp();
        DisposeTargets();
        Logger.GetSawmill("cmu.lighting").Warning(
            $"Cinematic lighting paused for this viewport. Retrying in 10 seconds. Failed to allocate {error.Message}. {error.InnerException}");
        return false;
    }

    private void DisposeTargets()
    {
        Blockers?.Dispose();
        Blockers = default!;
        Emission?.Dispose();
        Emission = default!;
        OpticalSeeds?.Dispose();
        OpticalSeeds = default!;
        Contact?.DisposePages();
        Silhouettes?.Dispose();
        Silhouettes = null;
        Bodies?.Dispose();
        Bodies = null;
        Material?.InvalidateMask();
        Materials?.Dispose();
        Materials = null;
        Irradiance?.Dispose();
        Irradiance = null;
        Reflections?.Dispose();
        Reflections = null;
        AtmosphereTarget?.Dispose();
        AtmosphereTarget = null;
        Density?.Dispose();
        Density = null;
        NativeLightCopy?.Dispose();
        NativeLightCopy = null;
        foreach (var target in Pyramid)
            target?.Dispose();
        Pyramid = Array.Empty<IRenderTexture>();
        _targetBytes = 0;
        SurfacePrepared = false;
    }

    public void Dispose()
    {
        DisposeTargets();
        Bloom.Dispose();
        Contact?.Dispose();
        Water?.Dispose();
        Spill?.Dispose();
        Atmosphere?.Dispose();
        Composite.Dispose();
        Diagnostic.Dispose();
        SurfaceComposite?.Dispose();
        ContactComposite?.Dispose();
        DeckComposite?.Dispose();
        LightComposite?.Dispose();
        LightCopy?.Dispose();
        Occlusion.Dispose();
    }
}
