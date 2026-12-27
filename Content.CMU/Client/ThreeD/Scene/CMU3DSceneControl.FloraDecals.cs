using System.Numerics;
using Content.Client.Decals;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Decals;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DSceneControl
{
    private List<Entity<MapGridComponent>> _decalGrids = [];
    private readonly record struct FloraDecalPlane(Texture Texture, Vector2 LocalCenter, Angle Angle,
        bool SnapCardinals, Color Tint, int ZIndex, DecalIndex Index);

    private static int CompareGridDecals(FloraDecalPlane a, FloraDecalPlane b) =>
        (a.ZIndex, a.Index.Chunk.X, a.Index.Chunk.Y, a.Index.Id).CompareTo(
            (b.ZIndex, b.Index.Chunk.X, b.Index.Chunk.Y, b.Index.Id));

    // Each page occupies one sprite-atlas cell at the native 32 pixels per tile.
    private const int PageTiles = SpriteCell / EyeManager.PixelsPerMeter;
    private sealed record GridDecalPage(Vector2 LocalCenter, float Height)
    {
        public readonly List<(FloraDecalPlane Decal, float Yaw)> Layers = [];
    }

    internal static (Vector2i First, Vector2i Last) GridDecalPageBounds(Vector2 center, Vector2 size, float angle)
    {
        var rotation = Matrix3x2.CreateRotation(angle);
        var half = .5f * (MathF.Abs(rotation.M11) * size + MathF.Abs(rotation.M12) * new Vector2(size.Y, size.X));
        var min = (center - half) / PageTiles;
        var max = (center + half) / PageTiles;
        return (new Vector2i((int)MathF.Floor(min.X), (int)MathF.Floor(min.Y)),
            new Vector2i((int)MathF.Ceiling(max.X) - 1, (int)MathF.Ceiling(max.Y) - 1));
    }

    private List<BillboardCandidate> CollectFloraDecals(SpriteSystem sprites, SharedTransformSystem transforms, CMU3DElevationSystem elevation,
        CMU3DCameraFrame camera)
    {
        var maps = _entities.System<SharedMapSystem>();
        var decals = _entities.System<DecalSystem>();
        var candidates = new List<BillboardCandidate>();
        var worldBounds = Box2.CenteredAround(SceneOrigin + new Vector2(camera.Origin.X, camera.Origin.Y),
            new Vector2(2 * VisibleRadius + 4));
        foreach (var map in SceneMaps)
        {
            _decalGrids.Clear();
            maps.FindGridsIntersecting(map, worldBounds, ref _decalGrids);
            foreach (var grid in _decalGrids)
            {
                var xform = _entities.GetComponent<TransformComponent>(grid.Owner);
                var localBounds = transforms.GetInvWorldMatrix(xform).TransformBox(worldBounds);
                var worldMatrix = transforms.GetWorldMatrix(xform);
                var gridYaw = transforms.GetWorldRotation(xform);
                var eyeYaw = new Angle(MathF.Atan2(camera.Right.Y, camera.Right.X));
                var cardinal = (gridYaw - eyeYaw).GetCardinalDir().ToAngle();
                var elevationField = elevation.Field(grid.Owner);
                var deck = (elevation.Depth(xform.MapUid) - SceneDepth) * CMU3DZProjection.StoryHeight;
                var pages = new Dictionary<(Vector2i Cell, float Height), GridDecalPage>();
                // CMU14 - the query checks the lower-left anchor, not the artwork.
                // Charon's largest saved frame is 11 tiles wide and high. The
                // ordinary query already has two tiles of margin on each side.
                var anchors = new Box2(localBounds.BottomLeft - new Vector2(9), localBounds.TopRight);
                var visible = localBounds.Enlarged(-2);
                foreach (var (index, decal) in decals.GetDecalsIntersecting(grid.Owner, anchors))
                {
                    if (!_prototypes.TryIndex<DecalPrototype>(decal.Id, out var proto) ||
                        decal.Color is { A: <= 0 })
                        continue;
                    var texture = sprites.Frame0(proto.Sprite);
                    var size = (Vector2)texture.Size / EyeManager.PixelsPerMeter;
                    // CMU14 - only admit new anchors when their frame reaches
                    // the view. All saved oversized frames are grid aligned.
                    var extra = !localBounds.Contains(decal.Coordinates);
                    if (extra && (size.X <= 2 && size.Y <= 2 ||
                        !new Box2(decal.Coordinates, decal.Coordinates + size).Intersects(visible)))
                        continue;
                    var source = new FloraDecalPlane(texture, decal.Coordinates + size / 2, decal.Angle, proto.SnapCardinals,
                        decal.Color ?? Color.White, decal.ZIndex, index);
                    var height = deck + (elevationField?.Height(source.LocalCenter) ?? 0) + .005f;
                    var world = Vector2.Transform(source.LocalCenter, worldMatrix) - SceneOrigin;
                    if (!camera.IntersectsSphere(new Vector3(world, height), size.Length() / 2))
                        continue;
                    var angle = (float)(source.Angle - (source.SnapCardinals ? cardinal : Angle.Zero)).Reduced().Theta;
                    var (first, last) = GridDecalPageBounds(source.LocalCenter, size, angle);
                    for (var x = first.X; x <= last.X; x++)
                    for (var y = first.Y; y <= last.Y; y++)
                    {
                        var cell = new Vector2i(x, y);
                        // CMU14 - keep off-screen pages out of the shared sprite atlas.
                        if (extra && !Box2.CenteredAround((new Vector2(x, y) + new Vector2(.5f)) * PageTiles,
                            new Vector2(PageTiles)).Intersects(visible))
                            continue;
                        if (!pages.TryGetValue((cell, height), out var page))
                        {
                            page = new GridDecalPage((new Vector2(x, y) + new Vector2(.5f)) * PageTiles, height);
                            pages.Add((cell, height), page);
                        }
                        page.Layers.Add((source, angle));
                    }
                }
                foreach (var page in pages.Values)
                {
                    var plane = new BillboardCandidate(grid.Owner, null, xform, default, Angle.Zero, 0,
                        Vector2.One, new Vector2(PageTiles), default, default, false, false, false, true,
                        CMU3DOutdoorSprite.FloraDecal, -MathF.PI / 2, null, page);
                    candidates.Add(PositionDecalPage(plane, page, transforms));
                }
            }
        }
        candidates.Sort((a,b) =>
        {
            var distance = Vector3.DistanceSquared(a.Center, camera.Origin).CompareTo(Vector3.DistanceSquared(b.Center, camera.Origin));
            return distance != 0 ? distance : (a.Uid, a.Center.Z, a.Center.X, a.Center.Y).CompareTo((b.Uid, b.Center.Z, b.Center.X, b.Center.Y));
        });
        for (var i = 0; i < Math.Min(candidates.Count, DecalPageLimit); i++)
            _billboardCandidates.Add(candidates[i]);
        return candidates;
    }

    private static void DrawDecalPage(IRenderHandle render, GridDecalPage page, Vector2 cell)
    {
        var handle = render.DrawingHandleScreen;
        render.SetScissor(UIBox2i.FromDimensions((int)cell.X, (int)cell.Y, SpriteCell, SpriteCell));
        try
        {
            page.Layers.Sort((a,b) => CompareGridDecals(a.Decal,b.Decal));
            foreach (var (decal, yaw) in page.Layers)
            {
                handle.SetTransform(GridDecalDrawTransform(decal.LocalCenter, page.LocalCenter, yaw, cell));
                var pixels = (Vector2)decal.Texture.Size;
                handle.DrawTextureRect(decal.Texture, UIBox2.FromDimensions(-pixels / 2, pixels), decal.Tint);
            }
        }
        finally
        {
            handle.SetTransform(Matrix3x2.Identity);
            render.SetScissor(null);
        }
    }

    internal static Matrix3x2 GridDecalDrawTransform(Vector2 center, Vector2 pageCenter, float yaw, Vector2 cell)
    {
        var delta = (center - pageCenter) * EyeManager.PixelsPerMeter;
        var pixels = cell + new Vector2(SpriteCell / 2f) + new Vector2(delta.X, -delta.Y);
        return Matrix3x2.CreateRotation(-yaw) * Matrix3x2.CreateTranslation(pixels);
    }

    private BillboardCandidate PositionDecalPage(BillboardCandidate plane, GridDecalPage page, SharedTransformSystem transforms)
    {
        var world = Vector2.Transform(page.LocalCenter, transforms.GetWorldMatrix(plane.Transform));
        return plane with { Center = new Vector3(world - SceneOrigin, page.Height),
            PlaneYaw = (float)transforms.GetWorldRotation(plane.Transform).Reduced().Theta };
    }
}
