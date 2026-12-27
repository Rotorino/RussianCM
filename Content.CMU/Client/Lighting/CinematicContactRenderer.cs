using System.Numerics;
using System.Runtime.InteropServices;
using Content.Client.CMU14.Lighting.Configuration;
using Content.Shared._RMC14.Armor.ThermalCloak;
using Content.Shared._RMC14.Entrenching;
using Content.Shared._RMC14.Stealth;
using Content.Shared._RMC14.Xenonids.Invisibility;
using Content.Shared.CMU14.Lighting;
using Content.Shared.CMU14.Yautja;
using Content.Shared.Humanoid;
using Content.Shared.Item;
using Content.Shared.Mobs.Components;
using Content.Shared.Standing;
using Content.Shared.Stealth.Components;
using Content.Shared.Tag;
using Robust.Client.ComponentTrees;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Client.Utility;
using Robust.Shared.Graphics.RSI;
using Robust.Shared.Physics;
using Robust.Shared.Physics.Components;
using Robust.Shared.Prototypes;
using Depth = Content.Shared.DrawDepth.DrawDepth;

namespace Content.Client.CMU14.Lighting;

/// <summary>
/// Build a silhouette and cross-section per caster, then project it into blocker B for each nearby lamp.
/// The atlas stays private to this viewport. Only the FOV-tested result is applied to the floor.
/// </summary>
internal sealed partial class CinematicContactRenderer : IDisposable
{
    internal const int PageSize = 128;
    private const int Columns = 8;
    private const int Cell = 80;
    private static readonly ProtoId<TagPrototype> Platform = "Platform";
    private readonly TagSystem _tags;
    private readonly StandingStateSystem _standing;
    private readonly CinematicRenderContext _frame;
    private readonly CinematicMaterialRenderer _visibility;
    private readonly CinematicOcclusionRenderer _occlusion;
    private readonly CinematicLightingQuality _quality;
    private readonly IEntityManager _entities;
    private readonly SpriteTreeSystem _tree;
    private readonly SpriteSystem _sprites;
    private readonly SharedTransformSystem _transform;
    private readonly CinematicShaderPool _shaders;
    private readonly CinematicShaderPool _masks;
    private Binding?[] _bindings;
    private MaskBinding?[] _maskBindings;
    private readonly List<Caster> _casters;
    internal int CasterCount => _frame.Controls.Contacts ? _casters.Count : 0;
    internal int DetailedCount { get; private set; }
    internal int CastCount => _frame.Controls.Contacts ? _projections.Count : 0;
    private readonly List<Projection> _projections;
    private Prepared[] _prepared;
    private readonly Projection[] _lights;
    private readonly IClyde _clyde;
    private readonly List<IRenderTexture> _extraPages = new();
    private int _lowWaterFrames;
    private int _page;
    private int _usedLayers;
    internal int ExtraPageCount => _extraPages.Count;
    private readonly Action _draw;
    private readonly Action _drawAtlas;
    private Vector2 _right;
    private Vector2 _up;
    private Texture _atlas = default!;
    private Texture _bodies = default!;
    public Vector2i AtlasSize { get; }

    public CinematicContactRenderer(IClyde clyde, IEntityManager entities, IPrototypeManager prototypes,
        CinematicRenderContext frame, CinematicMaterialRenderer visibility,
        CinematicOcclusionRenderer occlusion, CinematicLightingQuality quality)
    {
        _frame = frame;
        _visibility = visibility;
        _entities = entities;
        _occlusion = occlusion;
        _quality = quality;
        _tree = entities.System<SpriteTreeSystem>();
        _tags = entities.System<TagSystem>();
        _standing = entities.System<StandingStateSystem>();
        _sprites = entities.System<SpriteSystem>();
        _transform = entities.System<SharedTransformSystem>();
        var ultra = quality.Level >= 4;
        _clyde = clyde;
        var lights = ultra ? 4 : 3;
        const int layers = PageSize;
        AtlasSize = new Vector2i(Columns * Cell, PageSize / Columns * Cell);
        _lights = new Projection[lights + 1];
        _casters = new List<Caster>(PageSize + 1);
        _prepared = new Prepared[PageSize];
        _projections = new List<Projection>(PageSize * lights);
        _bindings = new Binding?[PageSize * (lights + 1)];
        _shaders = new CinematicShaderPool(prototypes.Index<ShaderPrototype>("CMUCinematicContact"), _bindings.Length, initializeLightMask: true);
        _masks = new CinematicShaderPool(prototypes.Index<ShaderPrototype>("CMUCinematicSilhouette"), layers);
        _maskBindings = new MaskBinding?[layers];
        _erase = prototypes.Index<ShaderPrototype>("CMUCinematicSilhouette").InstanceUnique();
        _erase.SetParameter("erase_cell", true);
        _cells = new AtlasCell[PageSize];
        _slots = new int[PageSize];
        for (var i = 0; i < PageSize; i++)
            _cells[i] = new AtlasCell(lights);
        _volumeShaders = new CinematicShaderPool(prototypes.Index<ShaderPrototype>("CMUCinematicGround"), quality.Sources + 1);
        InitializeReceivers(prototypes);
        InitializeSolids(prototypes);
        _draw = Draw;
        _drawAtlas = DrawAtlas;
    }

    public void Render(IRenderTexture mask, IRenderTexture atlas, IRenderTexture? bodies = null)
    {
        AtlasUpdates = ProjectionBuilds = DetailedCount = BatchedCount = 0;
        if (!_frame.Controls.Contacts)
            return;

        var receive = bodies != null && _frame.Controls.Direct && _frame.Sources.Count > 0;
        var bodyTexture = receive ? bodies!.Texture : Texture.Black;
        _reset = !ReferenceEquals(atlas, _target) || _map != _frame.Map;
        if (_reset || !ReferenceEquals(_bodies, bodyTexture))
        {
            _bodies = bodyTexture;
            Array.Clear(_solidBindings);
            Array.Clear(_bindings);
        }
        if (_reset)
        {
            DisposePages();
            _target = atlas;
            _map = _frame.Map;
            _owners.Clear();
            foreach (var cell in _cells)
                cell.Release();
        }

        _atlas = atlas.Texture;
        Prepare();
        if (_reset || AtlasUpdates > 0)
            RenderPages(atlas);
        if (receive)
            DrawReceivers(bodies!);
        _frame.Render(mask, _draw);
    }

    private void Prepare()
    {
        _right = Vector2.Normalize(_frame.WorldX);
        _up = Vector2.Normalize(_frame.WorldY);
        _casters.Clear();
        foreach (var batch in _activeBatches)
            batch.Vertices.Clear();
        _activeBatches.Clear();
        _groups.Clear();
        _usedLayers = 0;
        _projections.Clear();
        var state = this;
        _tree.QueryAabb(ref state,
            static (ref CinematicContactRenderer renderer, in ComponentTreeEntry<SpriteComponent> entry) =>
                renderer.Consider(entry), _frame.Map, _frame.Bounds.CalcBoundingBox().Enlarged(1.5f));

        EnsurePages();
        AssignCells();
        TrackLights();
        var casters = CollectionsMarshal.AsSpan(_casters);
        for (var i = 0; i < casters.Length; i++)
        {
            ref readonly var caster = ref casters[i];
            var pose = GetPose(caster);
            var slot = _slots[i];
            var cell = _cells[slot];
            var start = _projections.Count;
            cell.PartCount = 0;
            if (!caster.Actor && (pose.Flat || pose.Standing))
                pose = PrepareSolid(cell, caster, pose);
            var masked = StageSilhouette(slot, caster, pose);
            if (masked)
                DetailedCount++;
            if (masked && _frame.Controls.Direct && _frame.Sources.Count > 0)
                Project(cell, caster, pose);
            else
                cell.Count = -1;

            // Transparent helpers have no silhouette. A real, visible object
            // never loses its projections to another entity's distance rank.
            _prepared[i] = new Prepared(pose, start, _projections.Count, masked, slot);
        }
    }

    private bool Consider(in ComponentTreeEntry<SpriteComponent> entry)
    {
        var sprite = entry.Component;
        var xform = entry.Transform;
        var uid = entry.Uid;
        if (sprite.DrawDepth == (int) Depth.FloorTiles)
        {
            _visibility.CollectDeck(uid, sprite, xform);
            return true;
        }
        if (!sprite.Visible || sprite.ContainerOccluded || sprite.Color.A < 0.98f
            || xform.ParentUid != xform.GridUid && xform.ParentUid != xform.MapUid)
            return true;
        // World mannequins have a complete, outfitted humanoid sprite but no mob state.
        var actor = _entities.HasComponent<MobStateComponent>(uid)
            || _entities.HasComponent<HumanoidProfileComponent>(uid);
        _entities.TryGetComponent<CMUCinematicContactComponent>(uid, out var contact);
        var item = !actor && _entities.HasComponent<ItemComponent>(uid);
        // Barricades switch between WallTops, Objects and OverMobs when rotated.
        // Sleeping items and soft fixtures still have a visible footprint.
        var rail = !actor && !item && _entities.HasComponent<BarricadeComponent>(uid);
        if (!actor && !rail && contact == null)
        {
            var physical = _entities.HasComponent<PhysicsComponent>(uid);
            var prop = sprite.DrawDepth is (int) Depth.Objects or (int) Depth.SmallObjects
                or (int) Depth.LargeObjects or (int) Depth.Mobs or (int) Depth.Items
                or (int) Depth.SmallMobs or (int) Depth.OverMobs or (int) Depth.DeadMobs;
            // Include freestanding props even when a mapper chose a different
            // draw depth. Floor decals, embedded machinery and walls aren't props.
            if (_tags.HasTag(uid, Platform) || !item && !(prop && (xform.Anchored || physical)
                    || physical && (UsesLocalAxes(_entities, uid) || IsVendor(_entities, uid)
                        || IsTable(_entities, uid) || IsPost(_entities, uid, sprite))))
                return true;
        }
        if (!_visibility.VisibleSurface(uid, xform)
            // Invisibility shaders leave the original sprite opaque in the silhouette atlas.
            || _entities.HasComponent<EntityActiveInvisibleComponent>(uid)
            || _entities.HasComponent<XenoActiveInvisibleComponent>(uid)
            || _entities.HasComponent<StealthComponent>(uid) || _entities.HasComponent<ThermalCloakUserComponent>(uid)
            || _entities.HasComponent<CMUYautjaOpticalCloakComponent>(uid)
            || _entities.HasComponent<YautjaCloakContextHiddenComponent>(uid)
            || _entities.TryGetComponent<OccluderComponent>(uid, out var blocker) && blocker.Enabled)
            return true;

        var (origin, rotation) = _transform.GetWorldPositionRotation(xform);
        _casters.Add(new Caster(uid, sprite, origin, rotation, actor, item, rail, contact));
        return true;
    }

    private bool StageSilhouette(int slot, in Caster caster, in Pose pose)
    {
        var sprite = caster.Sprite;
        if (sprite.AllLayers is not IReadOnlyList<ISpriteLayer> layers)
            return false;
        var eye = _frame.Viewport.Eye!.Rotation;
        var angle = (caster.Rotation + eye).Reduced().FlipPositive();
        var cell = _cells[slot];
        var used = 0;
        var origin = CellCenter(slot);
        var target = Matrix3x2.CreateScale(pose.Scale, -pose.Scale) * Matrix3x2.CreateTranslation(origin);
        if (pose.Humanoid)
            PrepareActorLayers(caster, layers.Count);
        var bodyAxis = pose.Humanoid
            ? BodyAxis(pose.Local, pose.Scale, new Vector2(origin.X, AtlasSize.Y - origin.Y))
            : Vector3.Zero;
        for (var i = 0; i < layers.Count; i++)
        {
            if (layers[i] is not SpriteComponent.Layer layer || layer.Blank || !layer.Visible
                || layer.CopyToShaderParameters != null || layer.Color.A < 0.5f)
                continue;
            var facing = RsiDirection.South;
            var texture = layer.Texture;
            if (layer.ActualRsi?.TryGetState(layers[i].RsiState, out var state) == true)
            {
                facing = SpriteComponent.Layer.GetDirection(state.RsiDirections, angle);
                // Apply the same directional bias and override order as SpriteSystem.RenderLayer.
                var dir = sprite.EnableDirectionOverride ? sprite.DirectionOverride.Convert(state.RsiDirections) : facing;
                dir = dir.OffsetRsiDir(layer.DirOffset);
                texture = state.GetFrame(dir, layers[i].AnimationFrame);
            }
            if (texture == null || texture == Texture.White)
                continue;
            layer.GetLayerDrawMatrix(facing, out var local);
            // Vehicles set NoRotation on the sprite, then opt individual layers back
            // into world rotation. Their manually counter-rotated RSI frames need both.
            var parent = pose.Local;
            if (sprite.GranularLayersRendering && layer.RenderingStrategy != LayerRenderingStrategy.UseSpriteStrategy)
            {
                var rotation = layer.RenderingStrategy switch
                {
                    LayerRenderingStrategy.NoRotation => Angle.Zero,
                    LayerRenderingStrategy.SnapToCardinals => angle - angle.RoundToCardinalAngle(),
                    _ => angle,
                };
                parent = sprite.LocalMatrix * Matrix3Helpers.CreateTransform(Vector2.Zero, rotation);
            }
            parent.Translation -= pose.Local.Translation;
            var transform = local * parent * target;
            var rect = Box2.CenteredAround(Vector2.Zero, texture.Size / (float) EyeManager.PixelsPerMeter);
            // Oversized or rotated overlays must never write into a neighbouring cell.
            var region = transform.TransformBox(rect);
            var radius = Vector2.Abs(region.Center - origin) + region.Size * 0.5f;
            if (Math.Max(radius.X, radius.Y) > Cell * 0.5f - 1f)
                continue;

            var corners = caster.Actor || pose.Standing || caster.Item || pose.Span > 1.5f
                ? FrameCorners(texture) : Vector4.Zero;
            var layerIndex = used++;
            // The receiver pass needs this same clipped area, including the
            // transforms of held items. Avoid a second matrix pass over all layers.
            cell.FrameBounds = layerIndex == 0 ? region : cell.FrameBounds.Union(region);
            var section = pose.Humanoid ? _layerDepth[i] : 0f;
            var profile = new Vector4(bodyAxis, pose.Flat ? -section : section);
            var next = new MaskLayer(texture, transform, rect, new MaskBinding(corners, profile));
            if (layerIndex == cell.Layers.Count)
            {
                cell.Layers.Add(next);
                cell.Dirty = true;
            }
            else if (cell.Layers[layerIndex] != next)
            {
                cell.Layers[layerIndex] = next;
                cell.Dirty = true;
            }
        }

        if (cell.Layers.Count > used)
        {
            cell.Layers.RemoveRange(used, cell.Layers.Count - used);
            cell.Dirty = true;
        }
        if (cell.Dirty)
        {
            AtlasUpdates++;
            _dirtyPages[slot / PageSize] = true;
        }
        return used > 0;
    }

    internal static Vector4 FrameCorners(Texture texture)
    {
        var size = (Vector2) texture.Size;
        var topLeft = Vector2.Zero;
        var full = size;
        if (texture is AtlasTexture atlas)
        {
            topLeft = atlas.SubRegion.TopLeft;
            full = atlas.SourceTexture.Size;
        }
        var lo = (topLeft + new Vector2(0.5f)) / full;
        var hi = (topLeft + size - new Vector2(0.5f)) / full;
        return new Vector4(lo.X, 1f - hi.Y, hi.X, 1f - lo.Y);
    }

    internal static Vector2 CellCenter(int slot) =>
        new((slot % Columns + 0.5f) * Cell, (slot % PageSize / Columns + 0.5f) * Cell);

    private void Draw()
    {
        var casters = CollectionsMarshal.AsSpan(_casters);
        var sources = CollectionsMarshal.AsSpan(_frame.Sources);
        var atlasSize = (Vector2) AtlasSize;
        for (var slot = 0; slot < casters.Length; slot++)
        {
            ref readonly var caster = ref casters[slot];
            ref readonly var prepared = ref _prepared[slot];
            if (!prepared.Masked)
                continue;
            var pose = prepared.Pose;
            var bindingIndex = prepared.Slot * _lights.Length;
            if (pose.Solid)
            {
                DrawSolid(caster, prepared);
                continue;
            }
            // Ordinary loose items share an atlas, pixel density and pivot.
            // Draw their extruded outlines in a single batch per light per page.
            if (CanBatch(caster, pose))
            {
                QueueVolume(caster, prepared);
                continue;
            }
            if (!pose.Flat)
            {
                var binding = new Binding(caster.Origin, pose.Foot, pose.Axis, pose.Size, pose.Strength, 0f, false, default, default);
                Bind(bindingIndex, binding, prepared);
                _frame.SetWorldTransform(Matrix3x2.Identity);
                var extent = Vector2.Abs(pose.Axis) * pose.Size.X + Vector2.Abs(new Vector2(-pose.Axis.Y, pose.Axis.X)) * pose.Size.Y;
                _frame.Handle.DrawRect(Box2.CenteredAround(pose.Foot, extent * 1.6f), Color.White);
                if (prepared.Start == prepared.End)
                    continue;
            }

            var center = CellCenter(prepared.Slot);
            center.Y = atlasSize.Y - center.Y;
            var texel = new Vector2(pose.Scale) / atlasSize;
            var uv = center / atlasSize;
            var pivot = uv + pose.Pivot * texel;
            var mapping = new Vector4(pivot.X, pivot.Y, texel.X, texel.Y);
            var half = new Vector2(Cell * 0.5f - 0.5f) / atlasSize;
            var cell = new Vector4(uv.X - half.X, uv.Y - half.Y, uv.X + half.X, uv.Y + half.Y);
            if (pose.Flat)
            {
                Bind(bindingIndex, new Binding(caster.Origin, pose.Foot, _right, pose.Size, pose.Strength, 0f, true, mapping, cell), prepared);
                _frame.SetWorldTransform(Matrix3x2.Identity);
                _frame.Handle.DrawRect(Box2.CenteredAround(pose.Foot, new Vector2(pose.Span * 2f)), Color.White);
            }
            for (var i = prepared.Start; i < prepared.End; i++)
            {
                var cast = _projections[i];
                var shader = Bind(bindingIndex + 1 + i - prepared.Start, new Binding(caster.Origin, pose.Foot, cast.Direction,
                    new Vector2(cast.Length, pose.Height), cast.Strength, cast.Reach, pose.Flat, mapping, cell, cast.Penumbra),
                    prepared, OwnerId(sources[cast.Source].Uid));
                _frame.BindSource(shader, sources[cast.Source]);
                if (pose.Flat)
                {
                    _frame.SetWorldTransform(Matrix3x2.Identity);
                    var sweep = cast.Direction * cast.Reach;
                    var area = new Vector2(pose.Span * 2f) + Vector2.Abs(sweep);
                    _frame.Handle.DrawRect(Box2.CenteredAround(pose.Foot + sweep * 0.5f, area), Color.White);
                    continue;
                }
                var projection = CinematicLightingGeometry.ShadowProjection(Vector2.Zero,
                    Vector2.UnitX, Vector2.UnitY, cast.Direction, cast.Length / pose.Height);
                projection.Translation = pose.Foot;
                _frame.SetWorldTransform(projection);
                var span = pose.Standing ? pose.Size.X * 0.65f + 0.2f : pose.Span;
                _frame.Handle.DrawRect(new Box2(-span, -0.08f, span, pose.Height + 0.1f), Color.White);
            }
        }
        _frame.SetWorldTransform(Matrix3x2.Identity);
        DrawVolumes();
        DrawSolidGroups();
    }

    private float OwnerId(EntityUid uid) => _owners.TryGetValue(uid, out var slot) ? ReceiverId(slot) : 0f;

    private ShaderInstance Bind(int slot, Binding binding, in Prepared prepared, float lamp = 0f)
    {
        binding = binding with
        {
            Owner = ReceiverId(prepared.Slot),
            Lamp = lamp,
            PhysicalHeight = prepared.Pose.PhysicalHeight,
        };
        var shader = _shaders.Get(slot);
        _frame.BindFrame(shader);
        if (_bindings[slot] != binding)
        {
            _bindings[slot] = binding;
            shader.SetParameter("contact_origin", binding.Origin);
            shader.SetParameter("contact_center", binding.Center);
            shader.SetParameter("contact_axis", binding.Axis);
            shader.SetParameter("contact_size", binding.Size);
            shader.SetParameter("contact_strength", binding.Strength);
            shader.SetParameter("shadow_reach", binding.Reach);
            shader.SetParameter("shadow_penumbra", binding.Penumbra);
            shader.SetParameter("grounded", binding.Flat);
            shader.SetParameter("silhouette_mapping", binding.Mapping);
            shader.SetParameter("silhouette_cell", binding.Cell);
            shader.SetParameter("silhouette_texture", AtlasFor(prepared.Slot));
            shader.SetParameter("body_texture", _bodies);
            shader.SetParameter("owner_id", binding.Owner);
            shader.SetParameter("lamp_id", binding.Lamp);
            shader.SetParameter("physical_height", binding.PhysicalHeight);
        }
        _frame.Handle.UseShader(shader);
        return shader;
    }

    public void Dispose()
    {
        DisposePages();
        DisposeReceivers();
        _solidShaders.Dispose();
        _erase.Dispose();
        _volumeShaders.Dispose();
        _masks.Dispose();
        _shaders.Dispose();
    }

    private readonly record struct Binding(Vector2 Origin, Vector2 Center, Vector2 Axis, Vector2 Size,
        float Strength, float Reach, bool Flat, Vector4 Mapping, Vector4 Cell, float Penumbra = 0f,
        float Owner = 0f, float Lamp = 0f, float PhysicalHeight = 0f);
    private readonly record struct Prepared(Pose Pose, int Start, int End, bool Masked, int Slot);
    private readonly record struct Projection(int Source, Vector2 Direction, float Length, float Reach,
        float Strength, float Penumbra);
    private readonly record struct Pose(Vector2 Foot, Vector2 Pivot, Vector2 Axis, Vector2 Size, float Strength,
        float Height, float Scale, Matrix3x2 Local, bool Standing, float GroundReach, float Span)
    {
        public bool Humanoid { get; init; }
        public float PhysicalHeight { get; init; }
        public Vector2 SolidAxis { get; init; }
        public Box2 SolidBounds { get; init; }
        public bool Solid => SolidBounds.Width > 0f;
        public bool Flat => GroundReach > 0f;
    }
    private readonly record struct Caster(EntityUid Uid, SpriteComponent Sprite, Vector2 Origin, Angle Rotation,
        bool Actor, bool Item, bool Rail, CMUCinematicContactComponent? Contact);
}
