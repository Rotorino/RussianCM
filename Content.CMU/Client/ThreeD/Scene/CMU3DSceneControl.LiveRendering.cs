using Content.Shared.Standing;
using Content.Shared.CMU14.ThreeD;
using System.Linq;
using System.Numerics;
using Content.Client.Clickable;
using Content.Client.Effects;
using Content.Shared._RMC14.Effect;
using Content.Shared.Mobs.Components;
using Content.Shared.Item;
using Content.Shared.Projectiles;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Client.Player;
using Robust.Shared.Graphics;
using Robust.Shared.Graphics.RSI;
using Robust.Shared.Map;
using SixLabors.ImageSharp.PixelFormats;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DSceneControl
{
    private const int BillboardLimit = 256;
    private const int DecalPageLimit = 256;
    private const int AtlasSlots = BillboardLimit + DecalPageLimit;
    // Preserve the original actor, decal, source-plane and pennant admission order.
    // The final decal pass can fill a 32 by 32 atlas at most (4096 pixels per side).
    private const int MaxAtlasSlots = 1024;
    private int BillboardColumns => _atlasCapacity > AtlasSlots ? 32 : 16;

    private static int RequiredAtlasCapacity(int count)
    {
        if (count <= BillboardLimit)
            return BillboardLimit;
        if (count <= AtlasSlots)
            return AtlasSlots;
        // Add four rows at a time. Keep the allocation until live resources are released.
        return Math.Min(MaxAtlasSlots, (count + 127) / 128 * 128);
    }
    private const int SpriteCell = 128;
    private const int BillboardTexels = 4;
    // The shader uses this exactly representable value for horizontal, half-open decal pages.
    private const float DecalPageLight = -.75f;
    [Dependency] private IEntityManager _entities = default!;
    [Dependency] private IPlayerManager _players = default!;
    private readonly List<EntityUid> _billboardEntities = [];
    private readonly HashSet<EntityUid> _liveSpriteEntities = [];
    private readonly List<BillboardCandidate> _billboards = [];
    private readonly record struct BillboardCandidate(EntityUid Uid, SpriteComponent? Sprite, TransformComponent Transform,
        Box2 Bounds, Angle Yaw, float PlaneYaw, Vector2 Scale, Vector2 Size, Vector3 Center, Vector3 Offset,
        bool FaceCamera, bool Combat, bool AlongTrajectory, bool Ground, CMU3DOutdoorSprite Outdoor, float Tilt, Direction? Direction,
        GridDecalPage? Page = null, Texture? ShadowTexture = null, float StreamerRise = 0)
    {
        public bool UprightSource => Outdoor is CMU3DOutdoorSprite.Fog or CMU3DOutdoorSprite.Flamingo;
        public float WorldScale => Combat || Ground || UprightSource || Outdoor == CMU3DOutdoorSprite.Streamer ? 1 : 1.6f;
        public Angle EyeRotation => FaceCamera || AlongTrajectory ? Angle.Zero : new Angle(-PlaneYaw);
    }
    private readonly List<BillboardCandidate> _billboardCandidates = [];
    private readonly List<BillboardCandidate> _outdoorPlanes = [];
    private readonly Rgba32[] _billboardPixels = new Rgba32[MaxAtlasSlots * BillboardTexels];
    private IRenderTexture? _spriteAtlas;
    private OwnedTexture? _billboardTexture;
    private int _atlasCapacity = BillboardLimit;
    private IClydeViewport? _lightViewport;
    private TimeSpan _nextLiveRender;
    private TimeSpan _nextLightingRender;
    private (Vector2 Origin, MapId Map, float Radius) _lightingRegion;
    public float Brightness { get; set; } = 1;

    private readonly Dictionary<EntityUid, byte> _hunterGlowRanks = [];

    private readonly HashSet<EntityUid> _boardCovers = [];

    public void SetBillboards(IReadOnlyList<EntityUid> entities, IReadOnlyDictionary<EntityUid, byte>? glowRanks = null, IReadOnlySet<EntityUid>? boardCovers = null)
    {
        _billboardEntities.Clear();
        _billboardEntities.AddRange(entities);
        _boardCovers.Clear();
        if (boardCovers != null)
            _boardCovers.UnionWith(boardCovers);
        _hunterGlowRanks.Clear();
        if (glowRanks != null)
            foreach (var (entity, rank) in glowRanks)
                _hunterGlowRanks[entity] = rank;
        _redraw = true;
    }

    protected override void Draw(IRenderHandle render)
    {
        if (FirstPerson && !_released && _hasScene && _gameTiming.RealTime >= _nextLiveRender)
        {
            PrepareLiveRendering(render);
            _redraw = true;
            _nextLiveRender = _gameTiming.RealTime + TimeSpan.FromSeconds(1.0 / 30);
        }
        if (FirstPerson && !_released && _hasScene)
        {
            UpdateBillboardPositions();
        }
        Draw(render.DrawingHandleScreen);
    }

    private void PrepareLiveRendering(IRenderHandle render)
    {
        var sprites = _entities.System<SpriteSystem>();
        var transforms = _entities.System<SharedTransformSystem>();
        var parameters = TextureLoadParameters.Default;
        parameters.Srgb = false;
        parameters.SampleParameters = new TextureSampleParameters { Filter = false };
        CollectBillboards(sprites, transforms);
        if (_billboardCandidates.Count > _atlasCapacity)
        {
            // Rebuild both textures together whenever the atlas layout changes.
            _atlasCapacity = RequiredAtlasCapacity(_billboardCandidates.Count);
            _spriteAtlas?.Dispose();
            _billboardTexture?.Dispose();
            _spriteAtlas = null;
            _billboardTexture = null;
        }
        _spriteAtlas ??= _clyde.CreateRenderTarget(new Vector2i(SpriteCell * BillboardColumns, SpriteCell * (_atlasCapacity / BillboardColumns)), RenderTargetColorFormat.Rgba8Srgb,
            new TextureSampleParameters { Filter = false }, "cmu-3d-live-sprites");
        _billboardTexture ??= _clyde.CreateBlankTexture<Rgba32>(new Vector2i(_atlasCapacity * BillboardTexels, 1), "cmu-3d-sprite-data", parameters);
        _billboards.Clear();
        var handle = render.DrawingHandleScreen;
        var previous = handle.GetTransform();
        try
        {
            handle.RenderInRenderTarget(_spriteAtlas, () =>
            {
                handle.SetTransform(Matrix3x2.Identity);
                foreach (var candidate in _billboardCandidates)
                {
                    var uid = candidate.Uid;
                    var sprite = candidate.Sprite;
                    var index = _billboards.Count;
                    var cell = new Vector2(index % BillboardColumns, index / BillboardColumns) * SpriteCell;
                    var position = cell + new Vector2(SpriteCell / 2f) -
                        candidate.Bounds.Center * new Vector2(1, -1) * (candidate.Scale * EyeManager.PixelsPerMeter);
                    if (candidate.Page is { } page)
                        DrawDecalPage(render, page, cell);
                    else if (candidate.ShadowTexture is { } texture)
                        handle.DrawTextureRect(texture, UIBox2.FromDimensions(cell,new Vector2(SpriteCell)),
                            candidate.Outdoor is CMU3DOutdoorSprite.Streamer or CMU3DOutdoorSprite.LandingSignDetail ? sprite?.Color : null);
                    else
                        render.DrawEntity(uid, position, candidate.Scale, candidate.Yaw, candidate.EyeRotation,
                            overrideDirection: candidate.Direction, sprite: sprite, xform: candidate.Transform, xformSystem: transforms);
                    _billboards.Add(candidate);
                    PackBillboard(index, candidate);
                }
            }, Color.Transparent);
        }
        finally { handle.SetTransform(previous); }
        UploadBillboardData();

        var region = (SceneOrigin, SceneMap, SceneRadius);
        if (_gameTiming.RealTime < _nextLightingRender && _lightingRegion == region)
            return;
        _lightingRegion = region;
        _nextLightingRender = _gameTiming.RealTime + TimeSpan.FromSeconds(.1);
        // Sample the normal game's map lighting, including power changes, roof shadows and occluders.
        _lightViewport ??= _clyde.CreateViewport(new Vector2i(384, 384), new TextureSampleParameters { Filter = true });
        _lightViewport.Eye = new Robust.Shared.Graphics.Eye
        {
            Position = new MapCoordinates(SceneOrigin, SceneMap),
            Zoom = new Vector2(SceneRadius * 2 * EyeManager.PixelsPerMeter / 384f),
            DrawFov = false,
            DrawLight = true,
        };
        _lightViewport.Render();
    }

    private void CollectBillboards(SpriteSystem sprites, SharedTransformSystem transforms)
    {
        _billboardCandidates.Clear();
        // Short-lived client effects and predicted projectiles can complete their entire
        // lifetime between static scene publications. Read their current replicated state.
        _liveSpriteEntities.Clear();
        _liveSpriteEntities.UnionWith(_billboardEntities);
        AddLiveSprites<MobStateComponent>();
        AddLiveSprites<ProjectileComponent>();
        AddLiveSprites<EffectVisualsComponent>();
        AddLiveSprites<RMCEffectComponent>();
        AddLiveSprites<CMU3DCombatVisualComponent>();
        var camera = Camera();
        var elevation = _entities.System<CMU3DElevationSystem>();
        foreach (var uid in _liveSpriteEntities)
        {
            if (uid == _players.LocalEntity ||
                !_entities.TryGetComponent(uid, out SpriteComponent? sprite) || !CMU3DOutdoorAppearance.SpriteVisible(sprite) ||
                !_entities.TryGetComponent(uid, out TransformComponent? xform) || !SceneMaps.Contains(xform.MapID) ||
                !_entities.TryGetComponent(uid, out MetaDataComponent? meta) ||
                (meta.Flags & (MetaDataFlags.Detached | MetaDataFlags.InContainer)) != 0)
                continue;
            sprites.ForceUpdate(uid);
            var yaw = transforms.GetWorldRotation(xform);
            var combat = _entities.HasComponent<ProjectileComponent>(uid) ||
                         _entities.HasComponent<CMU3DCombatVisualComponent>(uid);
            var along = _entities.TryGetComponent(uid, out CMU3DCombatVisualComponent? effect) && effect.AlongTrajectory;
            var prone = _entities.TryGetComponent(uid, out StandingStateComponent? standing) && !standing.Standing;
            var outdoor = _boardCovers.Contains(uid) ? CMU3DOutdoorSprite.CaveBoardCover : CMU3DOutdoorAppearance.ResolveBillboard(meta.EntityPrototype?.ID, sprite);
            var uprightSource = outdoor is CMU3DOutdoorSprite.Fog or CMU3DOutdoorSprite.Flamingo;
            var streamer = outdoor == CMU3DOutdoorSprite.Streamer;
            var upperSpan = streamer && meta.EntityPrototype?.ID is ("RMCStreamerPoleOffset1" or
                "RMCStreamerPoleOffset3" or "RMCStreamerOrangeOffset") && yaw.GetCardinalDir() == Direction.South;
            // The east sleeve's tie clamp stands one texel proud. Place its
            // faded source plane between the clamp and shaft to keep the tie
            // behind the sleeve and the lower mast in front of it.
            var streamerRise = upperSpan ? (meta.EntityPrototype?.ID == "RMCStreamerPoleOffset3" ? 15.75f : 15f)/32 : 0;
            var cord = streamer && sprite.AllLayers.Any(layer => layer is SpriteComponent.Layer actual &&
                actual.Visible && actual.State.Name == "streamer" &&
                actual.EffectiveDirection(yaw) is RsiDirection.East or RsiDirection.West);
            var faceCamera = !prone && !along && (combat || _entities.HasComponent<MobStateComponent>(uid) ||
                                       _entities.HasComponent<EffectVisualsComponent>(uid) || _entities.HasComponent<RMCEffectComponent>(uid));
            var ground = !faceCamera && !along && (cord || prone || _entities.HasComponent<ItemComponent>(uid) ||
                outdoor is CMU3DOutdoorSprite.Liquid or CMU3DOutdoorSprite.Chasm or CMU3DOutdoorSprite.Spiderling or
                    CMU3DOutdoorSprite.Glowshroom or CMU3DOutdoorSprite.ButcheredRemains or CMU3DOutdoorSprite.CaveBoardCover or CMU3DOutdoorSprite.GroundEffect or CMU3DOutdoorSprite.WallStain or CMU3DOutdoorSprite.HunterGlow);
            var portraitPosition = faceCamera && _entities.System<CMU3DLiveSceneSystem>().TryCabinRiderMount(uid,out var riderPosition,out _)
                ? riderPosition : transforms.GetWorldPosition(xform);
            var planeYaw = uprightSource ? MathF.Atan2(camera.Right.Y, camera.Right.X) : faceCamera ? BillboardFacing(portraitPosition, camera)
                : streamer || ground || sprite.NoRotation && !along ? 0f : (float) yaw.Reduced().Theta;
            // Rasterize portraits and beams in their own axes. Applying the 3D plane angle
            // again through DrawEntity's 2D eye transform spins the artwork inside the plane.
            var artYaw = faceCamera || along ? Angle.Zero : yaw;
            var eyeRotation = faceCamera || along ? Angle.Zero : new Angle(-planeYaw);
            Direction? direction = sprite.EnableDirectionOverride ? sprite.DirectionOverride
                : faceCamera ? (yaw - new Angle(planeYaw)).GetDir() : null;
            var bounds = Matrix3Helpers.CreateRotation(eyeRotation)
                .TransformBox(sprites.CalculateBounds((uid, sprite), default, artYaw, eyeRotation));
            if (bounds.Width <= 0 || bounds.Height <= 0) continue;
            var scale = along
                ? new Vector2((SpriteCell - 4) / (bounds.Width * EyeManager.PixelsPerMeter), (SpriteCell - 4) / (bounds.Height * EyeManager.PixelsPerMeter))
                : new Vector2((SpriteCell - 4) / (Math.Max(bounds.Width, bounds.Height) * EyeManager.PixelsPerMeter));
            if (outdoor is CMU3DOutdoorSprite.HunterGlow or CMU3DOutdoorSprite.ButcheredRemains or CMU3DOutdoorSprite.CaveBoardCover or CMU3DOutdoorSprite.WallStain && scale.X >= 1 && scale.Y >= 1)
                scale = Vector2.One;
            var size = new Vector2(SpriteCell) / (scale * EyeManager.PixelsPerMeter) * (combat || ground || uprightSource || streamer ? 1 : 1.6f);
            var candidate = new BillboardCandidate(uid, sprite, xform, bounds, artYaw, planeYaw, scale, size,
                default, default, faceCamera, combat, along, ground, outdoor, 0, direction, StreamerRise: streamerRise);
            candidate = PositionBillboard(candidate, transforms, elevation, camera);
            var center = candidate.Center;
            var radius = size.Length() / 2;
            // Include a margin for movement between atlas updates. Off-screen floors and
            // objects behind the camera must not consume the visible sprite budget.
            if (MathF.Abs(center.X - camera.Origin.X) > VisibleRadius + radius ||
                MathF.Abs(center.Y - camera.Origin.Y) > VisibleRadius + radius ||
                !camera.IntersectsSphere(center, radius + 1) && !(outdoor is CMU3DOutdoorSprite.WallStain or CMU3DOutdoorSprite.ButcheredRemains &&
                    camera.IntersectsSphere(center + Vector3.UnitZ * (CMU3DZProjection.StoryHeight / 2),
                        radius + CMU3DZProjection.StoryHeight / 2))) continue;
            _billboardCandidates.Add(candidate);
        }
        _billboardCandidates.Sort((a, b) =>
        {
            var priority = (b.FaceCamera || b.Combat).CompareTo(a.FaceCamera || a.Combat);
            if (priority != 0) return priority;
            var order = Vector3.DistanceSquared(a.Center, camera.Origin).CompareTo(Vector3.DistanceSquared(b.Center, camera.Origin));
            return order != 0 ? order : a.Uid.CompareTo(b.Uid);
        });
        // Admit nearby sources first, then composite the parallel smoke planes back to front.
        // CMU14 - dense permanent fog can exceed the ordinary sprite budget.
        // Retain the nearest overflow in distance order until all reserved passes finish.
        _outdoorPlanes.Clear();
        if (_billboardCandidates.Count > BillboardLimit)
        {
            for (var i = BillboardLimit; i < _billboardCandidates.Count &&
                 _outdoorPlanes.Count < MaxAtlasSlots - BillboardLimit; i++)
            {
                if (_billboardCandidates[i].Outdoor == CMU3DOutdoorSprite.Fog)
                    _outdoorPlanes.Add(_billboardCandidates[i]);
            }
            _billboardCandidates.RemoveRange(BillboardLimit, _billboardCandidates.Count - BillboardLimit);
        }
        var decalPages = CollectFloraDecals(sprites, transforms, elevation, camera);
        CollectSourcePlanes(transforms,elevation,camera);
        CollectPennantSides(transforms, elevation);
        // Keep the reserved pages and all previously admitted sprites. Dense stacks
        // can use additional cells only after source planes and pennant sides.
        for (var i = DecalPageLimit; i < decalPages.Count && _billboardCandidates.Count < MaxAtlasSlots; i++)
            _billboardCandidates.Add(decalPages[i]);
        // Fog uses only remaining cells and joins the normal back-to-front sort.
        var remaining = MaxAtlasSlots - _billboardCandidates.Count;
        if (_outdoorPlanes.Count > remaining)
            _outdoorPlanes.RemoveRange(remaining, _outdoorPlanes.Count - remaining);
        foreach (var candidate in _billboardCandidates)
            if (candidate.Outdoor != CMU3DOutdoorSprite.None)
                _outdoorPlanes.Add(candidate);
        if (_outdoorPlanes.Count == 0)
            return;
        _billboardCandidates.RemoveAll(c => c.Outdoor != CMU3DOutdoorSprite.None);
        _outdoorPlanes.Sort((a, b) =>
        {
            var order = camera.Depth(b.Center).CompareTo(camera.Depth(a.Center));
            if (order != 0) return order;
            return a.Uid.CompareTo(b.Uid);
        });
        OrderCoincidentStains(transforms);
        _billboardCandidates.AddRange(_outdoorPlanes);
    }

    private void CollectPennantSides(SharedTransformSystem transforms, CMU3DElevationSystem elevation)
    {
        // The edge-on RSI is only a pixel wide. Its horizontal line and the
        // vertical pennants below it must fade together when viewed from the side.
        var count = _billboardCandidates.Count;
        for (var i=0; i<count && _billboardCandidates.Count<AtlasSlots; i++)
        {
            var cord = _billboardCandidates[i];
            if (cord.Outdoor != CMU3DOutdoorSprite.Streamer || !cord.Ground || cord.Sprite is not { } sprite ||
                !_entities.TryGetComponent(cord.Uid,out MetaDataComponent? meta))
                continue;
            var direction = cord.Yaw.GetCardinalDir();
            var id = $"CMU3DPlanet{meta.EntityPrototype?.ID}{direction}";
            if (!_prototypes.TryIndex<CMU3DModelPrototype>(id,out var model) ||
                model.Parts.FirstOrDefault(p => p.SurfaceAxis == CMU3DSurfaceAxis.YZ) is not { Surface: { } surface } part ||
                !_prototypes.TryIndex(surface,out var art))
                continue;
            var offset = new Vector3(cord.Yaw.RotateVec(sprite.Offset),0) + (part.Min+part.Max)/2;
            var center = new Vector3(transforms.GetWorldPosition(cord.Transform)-SceneOrigin,
                elevation.PhysicalHeight(cord.Uid,SceneDepth))+offset;
            _billboardCandidates.Add(cord with { Offset=offset, Center=center, PlaneYaw=MathF.PI/2,
                Ground=false, Tilt=0, Size=new Vector2(part.Max.Y-part.Min.Y,part.Max.Z-part.Min.Z),
                ShadowTexture=PlaneTexture(art.AtlasIndex) });
        }
    }

    private void OrderCoincidentStains(SharedTransformSystem transforms)
    {
        if (_outdoorPlanes.Count(p => p.Outdoor == CMU3DOutdoorSprite.WallStain) < 2)
            return;
        var groups = _outdoorPlanes.Select((plane, slot) => (plane, slot))
            .Where(entry => entry.plane.Outdoor == CMU3DOutdoorSprite.WallStain)
            .GroupBy(entry => (entry.plane.Transform.ParentUid, entry.plane.Transform.LocalPosition, entry.plane.Center.Z));
        foreach (var group in groups)
        {
            if (group.Count() < 2)
                continue;
            // Clyde sorts equal-depth sprite entries by RenderOrder, projected
            // bounding-box bottom (flipped screen Y), then entity UID.
            var ordered = group.Select(entry => entry.plane).OrderBy(p => CMU3DOutdoorAppearance.StainDrawOrder(
                p.Sprite!.DrawDepth, p.Sprite.RenderOrder, transforms.GetWorldPosition(p.Transform).Y, p.Bounds.Bottom, p.Uid)).ToArray();
            var i = 0;
            foreach (var entry in group)
                _outdoorPlanes[entry.slot] = ordered[i++];
        }
    }

    private void AddLiveSprites<T>() where T : IComponent
    {
        var query = _entities.EntityQueryEnumerator<T, SpriteComponent>();
        while (query.MoveNext(out var uid, out _, out _))
            _liveSpriteEntities.Add(uid);
    }

    private BillboardCandidate PositionBillboard(BillboardCandidate billboard, SharedTransformSystem transforms,
        CMU3DElevationSystem elevation, CMU3DCameraFrame camera)
    {
        var position = transforms.GetWorldPosition(billboard.Transform);
        var mounted = _entities.System<CMU3DLiveSceneSystem>().TryCabinRiderMount(billboard.Uid,out var mount,out var deck);
        if (mounted)
            position=mount;
        var planeYaw = billboard.UprightSource ? MathF.Atan2(camera.Right.Y, camera.Right.X) :
            billboard.FaceCamera ? BillboardFacing(position, camera) : billboard.PlaneYaw;
        var right = new Vector3(MathF.Cos(planeYaw), MathF.Sin(planeYaw), 0);
        var origin = new Vector3(position - SceneOrigin,
            elevation.PhysicalHeight(billboard.Uid, SceneDepth)+deck);
        if (billboard.Combat) origin.Z += CMU3DCombatVisualComponent.WeaponHeight;
        var up = Vector3.UnitZ;
        var tilt = 0f;
        if (billboard.Ground)
        {
            // Item artwork is a top-down footprint, including transparent padding.
            // Keep it on its physical floor instead of raising it into an upright portrait.
            origin.Z += billboard.Outdoor switch
            {
                CMU3DOutdoorSprite.HunterGlow => .06f,
                CMU3DOutdoorSprite.GroundEffect when billboard.Sprite is { } effect =>
                    _entities.System<CMU3DLiveSceneSystem>().PuddlePlaneHeight(billboard.Uid, effect),
                _ => .01f,
            };
            up = Vector3.UnitY;
            tilt = -MathF.PI / 2;
        }
        else if (billboard.AlongTrajectory)
        {
            up = Vector3.Cross(camera.Origin - origin, right);
            up = up.LengthSquared() < .000001f ? Vector3.UnitZ : Vector3.Normalize(up);
            if (up.Z < 0) up = -up;
            tilt = MathF.Atan2(Vector3.Dot(up, new Vector3(right.Y, -right.X, 0)), up.Z);
        }
        var offset = right * (billboard.Bounds.Center.X * billboard.WorldScale) + up *
            (billboard.Combat || billboard.Ground ? billboard.Bounds.Center.Y : billboard.Bounds.Height / 2) * billboard.WorldScale;
        if (mounted && billboard.Sprite is {} rider)
        {
            // The portrait raster already includes the 2D buckle offset.
            // Its center follows the physical mounting lane in first person.
            var shift = _entities.System<Content.Client.CMU14.Dropship.MultiDeck.MohawkSeatSystem>()
                .AppliedSpriteOffset(billboard.Uid,rider);
            if (!rider.NoRotation)
                shift=(billboard.Yaw+billboard.EyeRotation).RotateVec(shift);
            offset -= right * (shift.X * billboard.WorldScale);
            if (billboard.Ground)
                offset -= up * (shift.Y * billboard.WorldScale);
        }
        if (billboard.Outdoor == CMU3DOutdoorSprite.Flamingo && billboard.Sprite is { } flamingo)
            offset = new Vector3(flamingo.Offset, 0) + Vector3.UnitZ * (billboard.Bounds.Height / 2);
        if (billboard.Outdoor == CMU3DOutdoorSprite.Streamer && billboard.Sprite is { } streamer)
        {
            var sourceOffset = billboard.Yaw.RotateVec(streamer.Offset);
            var center = billboard.Bounds.Center;
            // The edge-on RSI paints a line running along the top of the span.
            // All other states paint the post or pennants on its upright face.
            if (billboard.Ground)
            {
                origin.Z -= .01f;
                offset = new Vector3(center.X, center.Y - 1, 1);
            }
            else
                offset = new Vector3(center.X, sourceOffset.Y - .5f - billboard.StreamerRise,
                    .5f + center.Y - sourceOffset.Y + billboard.StreamerRise);
        }
        return billboard with { Center = origin + offset, Offset = offset, PlaneYaw = planeYaw, Tilt = tilt };
    }

    private float BillboardFacing(Vector2 position, CMU3DCameraFrame camera)
    {
        // Face the viewer's position, independently of where they are looking.
        var delta = new Vector2(camera.Origin.X, camera.Origin.Y) - (position - SceneOrigin);
        return MathF.Atan2(delta.X, -delta.Y);
    }

    private void PackBillboard(int index, BillboardCandidate billboard)
    {
        var start = index * BillboardTexels;
        _billboardPixels[start] = PackPair(billboard.Center.X, billboard.Center.Y);
        _billboardPixels[start + 1] = PackPair(billboard.Center.Z, billboard.Size.X);
        _billboardPixels[start + 2] = PackPair(billboard.Size.Y, billboard.PlaneYaw);
        var light = billboard.Page != null ? DecalPageLight
            : billboard.Outdoor == CMU3DOutdoorSprite.HunterGlow && _hunterGlowRanks.TryGetValue(billboard.Uid, out var rank) ? -3f - rank / 256f
            : billboard.Outdoor is CMU3DOutdoorSprite.Glowshroom or CMU3DOutdoorSprite.HunterGlow ? -2
            : billboard.Outdoor == CMU3DOutdoorSprite.CaveBoardCover ? -1.4375f
            : billboard.Outdoor == CMU3DOutdoorSprite.ButcheredRemains ? -1.375f
            : billboard.Outdoor == CMU3DOutdoorSprite.WallStain ? -1.25f
            : billboard.Outdoor != CMU3DOutdoorSprite.None ? -1
            : billboard.Combat ? 1 : 0;
        _billboardPixels[start + 3] = PackPair(billboard.Tilt, light);
    }

    private void UpdateBillboardPositions()
    {
        // Reuse the last artwork while applying this frame's interpolated transform and stair height.
        if (_billboardTexture == null)
            return;
        var transforms = _entities.System<SharedTransformSystem>();
        var elevation = _entities.System<CMU3DElevationSystem>();
        var camera = Camera();
        var changed = false;
        for (var i = 0; i < _billboards.Count; i++)
        {
            var billboard = _billboards[i];
            var next = billboard;
            if (!_entities.TryGetComponent(billboard.Uid, out TransformComponent? xform) ||
                !SceneMaps.Contains(xform.MapID) ||
                !_entities.TryGetComponent(billboard.Uid, out MetaDataComponent? meta) ||
                (meta.Flags & (MetaDataFlags.Detached | MetaDataFlags.InContainer)) != 0 ||
                (billboard.Page == null && (!_entities.TryGetComponent(billboard.Uid, out SpriteComponent? sprite) ||
                    !CMU3DOutdoorAppearance.SpriteVisible(sprite))))
                next = billboard with { Size = Vector2.Zero };
            else if (billboard.Page is { } page)
                next = PositionDecalPage(billboard, page, transforms);
            else if (billboard.ShadowTexture != null)
                next = billboard with { Center = new Vector3(transforms.GetWorldPosition(xform)-SceneOrigin,
                    elevation.PhysicalHeight(billboard.Uid,SceneDepth))+billboard.Offset };
            else
                next = PositionBillboard(billboard, transforms, elevation, camera);
            if (next == billboard)
                continue;
            changed = true;
            _billboards[i] = next;
            PackBillboard(i, next);
        }
        if (!changed)
            return;
        UploadBillboardData();
        _redraw = true;
    }

    private static Rgba32 PackPair(float a, float b)
    {
        var x = (ushort) Math.Clamp((int) MathF.Round(a * 1024 + 32768), 0, 65535);
        var y = (ushort) Math.Clamp((int) MathF.Round(b * 1024 + 32768), 0, 65535);
        return new Rgba32((byte) x, (byte) (x >> 8), (byte) y, (byte) (y >> 8));
    }

    private void UploadBillboardData()
    {
        var width = _atlasCapacity * BillboardTexels;
        _billboardTexture!.SetSubImage<Rgba32>(Vector2i.Zero, new Vector2i(width, 1), _billboardPixels.AsSpan(0, width));
    }

    private void PickBillboards(Vector3 origin, Vector3 ray, ref float distance, ref EntityUid? target, CMU3DSceneHit? crown)
    {
        var clickables = _entities.System<ClickableSystem>();
        var transforms = _entities.System<SharedTransformSystem>();
        foreach (var billboard in _billboards)
        {
            var right = new Vector3(MathF.Cos(billboard.PlaneYaw), MathF.Sin(billboard.PlaneYaw), 0);
            var up = billboard.Ground ? Vector3.UnitY : Vector3.UnitZ;
            var eye = new Robust.Shared.Graphics.Eye { Rotation = billboard.EyeRotation };
            var center = billboard.Center;
            var limit = distance;
            if (crown is { } hit && (billboard.Outdoor == CMU3DOutdoorSprite.WallStain && _encoding.Boxes[hit.BoxIndex].WallCrown ||
                billboard.Outdoor == CMU3DOutdoorSprite.CaveBoardCover && _encoding.Boxes[hit.BoxIndex].CaveBoardTop ||
                billboard.Outdoor == CMU3DOutdoorSprite.ButcheredRemains && _encoding.Boxes[hit.BoxIndex].StairTread ||
                billboard.Outdoor == CMU3DOutdoorSprite.HunterGlow && _encoding.Boxes[hit.BoxIndex].HunterGlowThreshold is { } threshold &&
                _hunterGlowRanks.TryGetValue(billboard.Uid, out var rank) && rank >= threshold) &&
                hit.Distance <= distance && hit.Position.Z - center.Z is > 0 and < CMU3DZProjection.StoryHeight)
            {
                center.Z = hit.Position.Z;
                limit += .001f;
            }
            if (billboard.Page != null || billboard.Combat || billboard.Size == Vector2.Zero ||
                !CMU3DTargeting.IntersectBillboard(origin, ray, center, billboard.Size, right, limit, out var t, out var local, up) ||
                !_entities.TryGetComponent(billboard.Uid, out SpriteComponent? sprite) ||
                !_entities.TryGetComponent(billboard.Uid, out TransformComponent? xform)) continue;
            var sourcePoint = transforms.GetWorldPosition(xform) + (-eye.Rotation).RotateVec(billboard.Bounds.Center + local / billboard.WorldScale);
            if (billboard.Outdoor == CMU3DOutdoorSprite.Streamer && billboard.ShadowTexture != null)
            {
                var hitOffset = billboard.Offset + right * local.X + up * local.Y;
                sourcePoint = transforms.GetWorldPosition(xform) + new Vector2(hitOffset.X, hitOffset.Y + hitOffset.Z);
                eye.Rotation = Angle.Zero;
            }
            if (!clickables.CheckClick((billboard.Uid, null, sprite, xform, null), sourcePoint, eye, true, out _, out _, out _,
                    visualRotation: billboard.Yaw, visualDirection: billboard.Direction)) continue;
            distance = t;
            target = billboard.Uid;
        }
    }

    private void ReleaseLiveRendering()
    {
        _lightViewport?.Dispose();
        _spriteAtlas?.Dispose();
        _billboardTexture?.Dispose();
        _lightViewport = null;
        _spriteAtlas = null;
        _billboardTexture = null;
        _atlasCapacity = BillboardLimit;
        _billboardEntities.Clear();
        _liveSpriteEntities.Clear();
        _billboardCandidates.Clear();
        _billboards.Clear();
    }
}
