using System.Numerics;
using Content.Shared.CMU14.Lighting;
using Content.Shared._RMC14.Water;
using Content.Shared.Fluids.Components;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Shared.Prototypes;
using Layer = Content.Client.CMU14.Lighting.CinematicMaterialRenderer.Layer;
using DrawDepth = Content.Shared.DrawDepth.DrawDepth;

namespace Content.Client.CMU14.Lighting;

/// <summary>Actual floor-water sprite coverage and its late, below-actor material response.</summary>
internal sealed class CinematicWaterSurfaceRenderer : IDisposable
{
    private readonly IEntityManager _entities;
    private readonly EntityLookupSystem _lookup;
    private readonly CinematicRenderContext _frame;
    private readonly CinematicMaterialRenderer _materials;
    private readonly HashSet<Entity<PuddleComponent>> _puddles = new();
    private int _waterLayers;
    private readonly HashSet<Entity<RMCWaterComponent>> _water = new();
    private readonly List<Layer> _layers = new(256);
    private readonly HashSet<EntityUid> _receivers = new();
    private readonly ShaderInstance _mask;
    private readonly ShaderInstance _reflection;
    private float _maskOpacity = -1f;
    private float _reflectionOpacity = -1f;

    public CinematicWaterSurfaceRenderer(IEntityManager entities, IPrototypeManager prototypes,
        CinematicRenderContext frame, CinematicMaterialRenderer materials)
    {
        _entities = entities;
        _lookup = entities.System<EntityLookupSystem>();
        _frame = frame;
        _materials = materials;
        _mask = prototypes.Index<ShaderPrototype>("CMUCinematicWaterMaterial").InstanceUnique();
        _reflection = prototypes.Index<ShaderPrototype>("CMUCinematicWaterReflection").InstanceUnique();
        var wet = prototypes.Index<CMUCinematicMaterialPrototype>("CMUWetFloor");
        var data = new Vector3(Math.Clamp(wet.Reflectivity * wet.SpecularStrength / 4f, 0f, 1f),
            wet.Roughness, wet.Stretch);
        _mask.SetParameter("water_material_data", data);
    }

    internal int LayerCount => _layers.Count;
    internal bool ContainsReceiver(EntityUid uid) => _receivers.Contains(uid);

    // Sample the current RSI alpha of pools and individual spills. Only BelowFloor
    // water needs a second pass after sprite rendering. Never redraw puddles over actors.
    public void DrawMask()
    {
        CollectMask();
        DrawCollectedMask();
    }

    internal void CollectMask()
    {
        var bounds = _frame.Bounds.CalcBoundingBox();
        _water.Clear();
        _layers.Clear();
        _receivers.Clear();
        _lookup.GetEntitiesIntersecting(_frame.Map, bounds, _water);
        foreach (var entity in _water)
        {
            Collect(entity.Owner, true);
            if (_layers.Count == CinematicMaterialRenderer.MaximumLayers)
                break;
        }
        _waterLayers = _layers.Count;
        _puddles.Clear();
        _lookup.GetEntitiesIntersecting(_frame.Map, bounds, _puddles);
        foreach (var entity in _puddles)
        {
            if (_layers.Count == CinematicMaterialRenderer.MaximumLayers)
                break;
            Collect(entity.Owner, false);
        }
    }

    internal void DrawCollectedMask()
    {
        if (_layers.Count == 0)
            return;
        _frame.Handle.UseShader(_mask);
        foreach (var layer in _layers)
        {
            _frame.SetWorldTransform(layer.Matrix);
            if (_maskOpacity != layer.Opacity)
            {
                _maskOpacity = layer.Opacity;
                _mask.SetParameter("receiver_opacity", layer.Opacity);
            }
            layer.Draw(_frame.Handle);
        }
        _frame.SetWorldTransform(Matrix3x2.Identity);
    }

    private void Collect(EntityUid entity, bool water)
    {
        if (!_entities.TryGetComponent<SpriteComponent>(entity, out var sprite)
            || water && sprite.DrawDepth != (int) DrawDepth.BelowFloor
            || !_entities.TryGetComponent<TransformComponent>(entity, out var xform)
            || !_materials.VisibleSurface(entity, xform))
            return;
        var firstLayer = _layers.Count;
        _materials.CollectLayers(sprite, xform, _layers);
        if (water && _layers.Count != firstLayer)
            _receivers.Add(entity);
    }

    public void DrawReflections(in OverlayDrawArgs args, Texture reflections, Texture blockers, float exposure)
    {
        if (_waterLayers == 0)
            return;
        _frame.BindFrame(_reflection);
        _reflection.SetParameter("target_size", (Vector2) args.Viewport.Size);
        BindResponse(_reflection, reflections, blockers, exposure);
        _reflection.SetParameter("native_light_texture", args.Viewport.LightRenderTarget.Texture);
        args.WorldHandle.UseShader(_reflection);
        for (var i = 0; i < _waterLayers; i++)
        {
            var layer = _layers[i];
            args.WorldHandle.SetTransform(layer.Matrix);
            if (_reflectionOpacity != layer.Opacity)
            {
                _reflectionOpacity = layer.Opacity;
                _reflection.SetParameter("receiver_opacity", layer.Opacity);
            }
            layer.Draw(args.WorldHandle);
        }
        args.WorldHandle.SetTransform(Matrix3x2.Identity);
        args.WorldHandle.UseShader(null);
    }

    public void BindResponse(ShaderInstance shader, Texture reflections, Texture blockers, float exposure)
    {
        shader.SetParameter("water_reflection_texture", reflections);
        shader.SetParameter("blocker_texture", blockers);
        shader.SetParameter("local_exposure", exposure);
    }

    public void Dispose()
    {
        _mask.Dispose();
        _reflection.Dispose();
    }
}
