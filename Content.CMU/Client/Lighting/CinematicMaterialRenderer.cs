using System.Numerics;
using System.Runtime.InteropServices;
using Content.Shared.CMU14.Lighting;
using Content.Client.CMU14.PlanetSky;
using Content.Shared.Weather;
using Content.Shared.Tag;
using DrawDepth = Content.Shared.DrawDepth.DrawDepth;
using Content.Shared.Light.Components;
using Content.Shared.Light.EntitySystems;
using Content.Shared.Maps;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.Lighting;

/// <summary>Content material mask, including inherited tile definitions and actual wet-floor puddles.</summary>
internal sealed class CinematicMaterialRenderer
{
    public CinematicWaterSurfaceRenderer? Water;
    internal const int MaximumLayers = 4096;
    private static readonly ProtoId<TagPrototype> Catwalk = "Catwalk";
    private static readonly ProtoId<TagPrototype> Carpet = "Carpet";
    private readonly List<Layer> _decks = new();
    internal int DeckLayerCount => _decks.Count;
    private readonly TagSystem _tags;
    private readonly IEntityManager _entities;
    private readonly SharedMapSystem _map;
    private readonly SharedTransformSystem _transform;
    private readonly EntityLookupSystem _lookup;
    private readonly ITileDefinitionManager _tiles;
    private readonly IPrototypeManager _prototypes;
    private readonly CinematicRenderContext _frame;
    private readonly ShaderInstance _unshaded;
    private readonly Action _draw;
    private readonly Dictionary<int, (Color Dry, bool RainSensitive)> _tileColors = new();
    private readonly CMUWindSystem _wind;
    private readonly SharedWeatherSystem _weather;
    private readonly SharedRoofSystem _roofs;
    private readonly Dictionary<Vector2i, Color> _roofColors = new();
    private readonly HashSet<Vector2i> _exactRoofTiles = new();
    private List<Entity<MapGridComponent>> _grids = new();
    private readonly List<(Matrix3x2 Matrix, int End)> _batches = new();
    private readonly List<WorldRect> _exposed = new();
    private readonly List<(Matrix3x2 Matrix, int End)> _weatherBatches = new();
    private EntityUid _wetMap;
    private float _wetTime;
    private float _wetness;
    private List<WorldRect> _rects = new(128);
    private List<WorldRect> _lastRects = new(128);
    private IRenderTexture? _lastTarget;
    private MaskFrame _lastMask;
    private readonly HashSet<Entity<CMUCinematicMaterialComponent>> _surfaces = new();
    private static readonly Color Ordinary = Encode(0f, 1f, 0f);

    public CinematicMaterialRenderer(IEntityManager entities, IPrototypeManager prototypes,
        ITileDefinitionManager tiles, CinematicRenderContext frame)
    {
        _entities = entities;
        _tags = entities.System<TagSystem>();
        _prototypes = prototypes;
        _tiles = tiles;
        _frame = frame;
        _map = entities.System<SharedMapSystem>();
        _wind = entities.System<CMUWindSystem>();
        _weather = entities.System<SharedWeatherSystem>();
        _roofs = entities.System<SharedRoofSystem>();
        _transform = entities.System<SharedTransformSystem>();
        _lookup = entities.System<EntityLookupSystem>();
        _unshaded = prototypes.Index<ShaderPrototype>("unshaded").Instance();
        _draw = Draw;
    }

    // No previous viewport target or exposure may survive a map transition or resize.
    internal void InvalidateMask()
    {
        _lastTarget = null;
        _lastMask = default;
        _lastRects.Clear();
        _exposed.Clear();
        _weatherBatches.Clear();
        _roofColors.Clear();
        _exactRoofTiles.Clear();
    }

    public void Render(IRenderTexture target)
    {
        _rects.Clear();
        _batches.Clear();
        _grids.Clear();
        _decks.Clear();
        _map.FindGridsIntersecting(_frame.Map, _frame.Bounds, ref _grids);
        var sky = _grids.Count == 0 ? default : _wind.Sample(_frame.MapUid);
        var elapsed = sky.Time - _wetTime;
        if (_wetMap != _frame.MapUid || !sky.Outdoor || elapsed < 0f)
            _wetness = 0f;
        _wetness = FilmWetness(_wetness, sky.Rain, elapsed);
        _wetMap = _frame.MapUid;
        _wetTime = sky.Time;
        var asphalt = Encode(0.04f + 1.15f * _wetness, 0.94f - 0.69f * _wetness, _wetness);
        var weather = CinematicAtmosphereRenderer.WeatherDensity(sky) > 0f
            && CinematicAtmosphereRenderer.HasActiveBeam(_frame);
        _exposed.Clear();
        _weatherBatches.Clear();
        foreach (var grid in _grids)
        {
            RoofComponent? roof = null;
            var checkedRoofs = false;
            var start = _rects.Count;
            var weatherStart = _exposed.Count;
            var tiles = _map.GetTilesIntersecting(grid.Owner, grid, _frame.Bounds);
            while (tiles.MoveNext(out var tile))
            {
                var definition = (ContentTileDefinition) _tiles[tile.Tile.TypeId];
                if (tile.Tile.IsEmpty || definition.CMUFallThrough)
                    continue;
                if (!_tileColors.TryGetValue(tile.Tile.TypeId, out var color))
                {
                    color = FindMaterial(definition);
                    _tileColors.Add(tile.Tile.TypeId, color);
                }
                var exposed = false;
                if (weather || color.RainSensitive && _wetness > 0f)
                {
                    // Match the weather stencil. One spatial query per grid, only when a
                    // visible tile needs it. Rebuild each pass for moving roofs and edits.
                    if (!checkedRoofs)
                    {
                        checkedRoofs = true;
                        if (_entities.TryGetComponent(grid.Owner, out roof))
                        {
                            var local = _transform.GetInvWorldMatrix(grid.Owner)
                                .TransformBox(_frame.Bounds.Enlarged(1f).CalcBoundingBox());
                            _roofs.GetEntityRoofColors((grid.Owner, grid.Comp, roof), local, _roofColors, _exactRoofTiles);
                        }
                    }
                    var index = tile.GridIndices;
                    var roofed = roof != null && _roofs.IsRooved((grid.Owner, grid.Comp, roof), index,
                        _exactRoofTiles.Contains(index), _roofColors.ContainsKey(index));
                    // Area rules, anchored blockers and upper floors still come from gameplay.
                    exposed = !roofed && _weather.CanWeatherAffect((grid.Owner, grid.Comp, roof), tile, roofed: false);
                }
                var bounds = _lookup.GetLocalBounds(tile, grid.Comp.TileSize);
                var wet = exposed && color.RainSensitive && _wetness > 0f;
                AppendTile(_rects, start, bounds, wet ? asphalt : color.Dry);
                if (weather && exposed)
                    AppendTile(_exposed, weatherStart, bounds, new Color(0f, 1f, 0f));
            }
            var matrix = _transform.GetWorldMatrix(grid.Owner);
            _batches.Add((matrix, _rects.Count));
            if (_exposed.Count > weatherStart)
                _weatherBatches.Add((matrix, _exposed.Count));
        }

        _roofColors.Clear();
        _exactRoofTiles.Clear();
        _surfaces.Clear();
        _lookup.GetEntitiesIntersecting(_frame.Map, _frame.Bounds.CalcBoundingBox(), _surfaces);
        Water?.CollectMask();

        // Recheck the actual visible tile runs, including current wetness and exposure.
        // A revision tick alone can miss two edits in one simulation tick. Dynamic layers
        // always repaint and invalidate the last dry target even if they disappear next frame.
        var reusable = _grids.Count == 1 && _surfaces.Count == 0 && Water is not { LayerCount: > 0 };
        var mask = default(MaskFrame);
        if (reusable)
        {
            var viewport = _frame.Viewport;
            var scale = viewport.RenderScale * (target.Size / (Vector2) viewport.Size);
            mask = new MaskFrame(_frame.MapUid, _grids[0].Owner,
                _batches[0].Matrix * target.GetWorldToLocalMatrix(viewport.Eye!, scale));
            if (ReferenceEquals(_lastTarget, target) && mask.Matches(_lastMask,
                    CollectionsMarshal.AsSpan(_rects), CollectionsMarshal.AsSpan(_lastRects)))
                return;
        }
        _lastTarget = null;
        _frame.Render(target, _draw, CinematicRenderContext.ClearColor);
        if (reusable)
        {
            _lastTarget = target;
            _lastMask = mask;
            (_rects, _lastRects) = (_lastRects, _rects);
        }
    }

    // Follow increasing rain immediately. A saturated road dries over one minute
    // of round time, including time spent off screen. Shelter is checked per tile.
    internal static float FilmWetness(float previous, float rain, float elapsed) =>
        Math.Clamp(Math.Max(rain, previous - Math.Max(elapsed, 0f) / 60f), 0f, 1f);

    internal bool HasWeatherExposure => _exposed.Count > 0;

    internal bool WeatherWithin(Vector2 position, float radiusSquared)
    {
        // Test the compact runs in grid space. Rotating their world bounding
        // boxes would admit dry rooms along a diagonal outside wall.
        var rects = CollectionsMarshal.AsSpan(_exposed);
        var start = 0;
        foreach (var (matrix, end) in _weatherBatches)
        {
            if (Matrix3x2.Invert(matrix, out var inverse))
            {
                var local = Vector2.Transform(position, inverse);
                for (var i = start; i < end; i++)
                {
                    if (CinematicAtmosphereRenderer.Reaches(local, radiusSquared, rects[i].Rect))
                        return true;
                }
            }
            start = end;
        }
        return false;
    }

    internal void DrawWeatherExposure()
    {
        _frame.Handle.UseShader(_unshaded);
        var rects = CollectionsMarshal.AsSpan(_exposed);
        var start = 0;
        foreach (var (matrix, end) in _weatherBatches)
        {
            _frame.SetWorldTransform(matrix);
            _frame.Handle.DrawRectsUnmodulated(rects[start..end]);
            start = end;
        }
    }

    internal readonly record struct MaskFrame(EntityUid Map, EntityUid Grid, Matrix3x2 Transform)
    {
        public bool Matches(MaskFrame previous, ReadOnlySpan<WorldRect> current, ReadOnlySpan<WorldRect> cached) =>
            this == previous && current.SequenceEqual(cached);
    }

    // The grid enumerator walks up each column. Never bridge a hole or a grid boundary.
    internal static void AppendTile(List<WorldRect> rects, int start, Box2 bounds, Color color)
    {
        if (rects.Count > start)
        {
            var previous = rects[^1];
            var rect = previous.Rect;
            if (rect.Top == bounds.Bottom && rect.Left == bounds.Left && rect.Right == bounds.Right
                && previous.Color == color)
            {
                rects[^1] = new WorldRect(new Box2(rect.BottomLeft, bounds.TopRight), color);
                return;
            }
        }
        rects.Add(new WorldRect(bounds, color));
    }

    private void Draw()
    {
        _frame.Handle.UseShader(_unshaded);
        var rects = CollectionsMarshal.AsSpan(_rects);
        var start = 0;
        foreach (var (matrix, end) in _batches)
        {
            _frame.SetWorldTransform(matrix);
            _frame.Handle.DrawRectsUnmodulated(rects[start..end]);
            start = end;
        }
        foreach (var entity in _surfaces)
        {
            if (!_prototypes.TryIndex(entity.Comp.Material, out var material))
                continue;
            DrawSurface(entity, entity.Comp.Size, entity.Comp.Offset,
                Encode(material.Reflectivity * material.SpecularStrength, material.Roughness, material.Stretch));
        }

        Water?.DrawCollectedMask();
    }

    // The contact pass already visits visible sprites. Keep only deck pieces over
    // gaps, where a rectangular tile mask would darken the lower level through holes.
    internal void CollectDeck(EntityUid uid, SpriteComponent sprite, TransformComponent xform)
    {
        if (_decks.Count >= MaximumLayers || sprite.DrawDepth != (int) DrawDepth.FloorTiles
            || xform.ParentUid != xform.GridUid && xform.ParentUid != xform.MapUid
            || !_tags.HasTag(uid, Catwalk) && !_tags.HasTag(uid, Carpet)
            || !VisibleSurface(uid, xform))
            return;
        if (xform.GridUid is { } grid && _entities.TryGetComponent<MapGridComponent>(grid, out var mapGrid))
        {
            var tile = _map.GetTileRef(grid, mapGrid, xform.Coordinates).Tile;
            if (!tile.IsEmpty && !((ContentTileDefinition) _tiles[tile.TypeId]).CMUFallThrough)
                return;
        }
        CollectLayers(sprite, xform, _decks, deck: true);
    }

    internal void DrawDeckShadows(DrawingHandleWorld handle)
    {
        foreach (var layer in _decks)
        {
            handle.SetTransform(layer.Matrix);
            layer.Draw(handle);
        }
        handle.SetTransform(Matrix3x2.Identity);
    }

    // Water and gratings must use the same current animation frame and transformation
    // as the visible sprite. For gratings only opaque texels are eligible.
    internal void CollectLayers(SpriteComponent sprite, TransformComponent xform, List<Layer> target, bool deck = false)
    {
        if (sprite.AllLayers is not IReadOnlyList<ISpriteLayer> layers)
            return;
        var eyeRotation = _frame.Viewport.Eye!.Rotation;
        var (position, rotation) = _transform.GetWorldPositionRotation(xform);
        var angle = (rotation + eyeRotation).Reduced().FlipPositive();
        var entityMatrix = Matrix3Helpers.CreateTransform(position,
            CinematicLightingGeometry.RenderedRotation(rotation, eyeRotation, sprite.NoRotation, sprite.SnapCardinals));
        var spriteMatrix = sprite.LocalMatrix * entityMatrix;
        for (var i = 0; i < Math.Min(layers.Count, 4) && target.Count < MaximumLayers; i++)
        {
            if (layers[i] is not SpriteComponent.Layer layer || !layer.Visible || layer.Blank)
                continue;
            var opacity = sprite.Color.A * layer.Color.A;
            if (opacity <= 0.01f || deck && opacity < 0.99f)
                continue;
            var direction = layer.EffectiveDirection(angle);
            Texture? texture = layer.Texture;
            if (layer.ActualRsi?.TryGetState(layers[i].RsiState, out var state) == true)
            {
                direction = layer.EffectiveDirection(state, angle,
                    sprite.EnableDirectionOverride ? sprite.DirectionOverride : null);
                texture = state.GetFrame(direction, layers[i].AnimationFrame);
            }
            if (texture == null || texture == Texture.White)
                continue;
            layer.GetLayerDrawMatrix(direction, out var local);
            target.Add(new Layer(texture, Box2.CenteredAround(Vector2.Zero, texture.Size / (float) EyeManager.PixelsPerMeter),
                local * spriteMatrix, opacity));
        }
    }

    internal readonly record struct Layer(Texture Texture, Box2 Bounds, Matrix3x2 Matrix, float Opacity)
    {
        public void Draw(DrawingHandleWorld handle) =>
            handle.DrawTextureRectRegion(Texture, Bounds, Color.White, new UIBox2(0, 0, Texture.Width, Texture.Height));
    }

    internal bool VisibleSurface(EntityUid uid, TransformComponent xform)
    {
        if (xform.MapID != _frame.Map)
            return false;
        var current = uid;
        for (var depth = 0; depth < 16; depth++)
        {
            if (_entities.TryGetComponent<MetaDataComponent>(current, out var metadata) && metadata.VisibilityMask != 1
                || _entities.TryGetComponent<SpriteComponent>(current, out var sprite)
                && (!sprite.Visible || sprite.ContainerOccluded || sprite.Color.A <= 0.01f))
                return false;
            if (!_entities.TryGetComponent<TransformComponent>(current, out var parent)
                || parent.ParentUid == EntityUid.Invalid || parent.ParentUid == xform.GridUid
                || parent.ParentUid == xform.MapUid)
                return true;
            current = parent.ParentUid;
        }
        return false;
    }

    private void DrawSurface(EntityUid uid, Vector2 size, Vector2 offset, Color color)
    {
        if (!_entities.TryGetComponent<TransformComponent>(uid, out var xform) || !VisibleSurface(uid, xform))
            return;
        _frame.SetWorldTransform(_transform.GetWorldMatrix(xform));
        _frame.Handle.DrawRect(Box2.CenteredAround(offset, size), color);
    }

    private (Color, bool) FindMaterial(ContentTileDefinition tile)
    {
        CMUCinematicMaterialPrototype? best = null;
        foreach (var material in _prototypes.EnumeratePrototypes<CMUCinematicMaterialPrototype>())
        {
            if ((best == null || material.Priority > best.Priority) && Matches(tile, material, 0))
                best = material;
        }
        return best == null ? (Ordinary, false)
            : (Encode(best.Reflectivity * best.SpecularStrength, best.Roughness, best.Stretch), best.RainSensitive);
    }

    private bool Matches(ContentTileDefinition tile, CMUCinematicMaterialPrototype material, int depth)
    {
        if (material.Tiles.Contains(tile.ID))
            return true;
        if (depth >= 16 || tile.Parents == null)
            return false;
        foreach (var parent in tile.Parents)
        {
            if (material.Tiles.Contains(parent)
                || _prototypes.TryIndex<ContentTileDefinition>(parent, out var parentTile)
                && Matches(parentTile, material, depth + 1))
                return true;
        }
        return false;
    }

    private static Color Encode(float reflectivity, float roughness, float stretch)
    {
        // Draw primitives convert colors from sRGB; undo that conversion for this linear data texture.
        return Color.ToSrgb(new Color(Math.Clamp(reflectivity / 4f, 0f, 1f),
            Math.Clamp(roughness, 0f, 1f), Math.Clamp(stretch, 0f, 1f), 1f));
    }
}
