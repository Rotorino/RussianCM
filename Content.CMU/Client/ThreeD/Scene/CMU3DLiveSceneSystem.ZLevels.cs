using System.Numerics;
using System.Linq;
using Content.Shared.CMU14.ZLevels.Core.Components;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;
using Robust.Shared.Map.Components;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly HashSet<EntityUid> _zStairEntities = [];

    private bool TryAddZStair(EntityUid uid, Vector2 origin, out bool admitted)
    {
        admitted = false;
        if (!TryComp(uid, out CMUZLevelHighGroundComponent? ground) || !ground.Stick ||
            ground.SupportOnlyFromAbove || ground.HeightCurve.Count < 2 ||
            ground.HeightCurve.Max() - ground.HeightCurve.Min() <= .01f ||
            !TryComp(uid, out TransformComponent? xform) || !xform.Anchored ||
            xform.MapUid is not { } map || xform.GridUid is not { } grid ||
            !TryComp(grid, out MapGridComponent? gridComp) || gridComp.TileSize != 1)
            return false;
        var tile = _map.TileIndicesFor(grid, gridComp, xform.Coordinates);
        var world = _map.GridTileToWorldPos(grid, gridComp, tile);
        var lower = _elevation.GroundAt(map, world);
        var upper = _elevation.GroundOffset(map, 1, world);
        var parts = CMU3DZProjection.StairParts(ground.HeightCurve,
            _transform.GetWorldRotation(uid).GetCardinalDir(), ground.Corner, lower, upper);
        if (_elevation.TryStair(uid, out var fitted) && fitted.PhysicsCurve.Count > 0)
            parts = CMU3DZProjection.StairParts([fitted.Top / CMU3DZProjection.StoryHeight,
                fitted.Bottom / CMU3DZProjection.StoryHeight],
                new Angle(MathF.Atan2(-fitted.Direction.X, fitted.Direction.Y)).GetCardinalDir(), false,
                0, 0);
        _entityBoxes.Clear();
        var yaw = (float) _transform.GetWorldRotation(grid).Theta;
        var painted = TryStairStrips(uid, parts, out var strips, out var tint, out var empty);
        for (var i = 0; i < parts.Length; i++)
        {
            if (painted && (empty & (1 << i)) != 0)
                continue;
            var part = parts[i];
            var center = (part.Min + part.Max) / 2;
            var xy = new Angle(yaw).RotateVec(new Vector2(center.X, center.Y));
            _entityBoxes.Add(new CMU3DSceneBox(new Vector3(world - origin + xy, center.Z),
                (part.Max - part.Min) / 2, yaw, painted ? tint : part.Color, uid,
                SurfaceIndex: painted ? _prototypes.Index(strips![i]).AtlasIndex : (ushort)0,
                SurfaceAxis: CMU3DSurfaceAxis.XY));
        }
        if (_boxes.Count + _entityBoxes.Count <= ViewPartLimit)
        {
            _boxes.AddRange(_entityBoxes);
            _zStairEntities.Add(uid);
            admitted = true;
        }
        else
            _mapRejectedParts += _entityBoxes.Count;
        return true;
    }
    internal bool TryStairStrips(EntityUid uid, CMU3DModelPart[] parts,
        out Robust.Shared.Prototypes.ProtoId<CMU3DSurfacePrototype>[]? strips, out Color tint, out int empty)
    {
        empty = 0;
        strips = null;
        tint = Color.White;
        if (parts.Length != 12 || MetaData(uid).EntityPrototype is not {} prototype ||
            !_prototypes.TryIndex<CMU3DStairSkinPrototype>("CMU3DCurve" + prototype.ID, out var skin) ||
            !TryComp(uid, out SpriteComponent? sprite) || sprite.Offset != skin.SourceOffset ||
            sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero)
            return false;
        var angle = _transform.GetWorldRotation(uid);
        foreach (var entry in sprite.AllLayers)
        {
            if (!entry.Visible || entry.Color.A <= 0 || !entry.RsiState.IsValid && entry.Texture == null)
                continue;
            if (strips != null || entry is not SpriteComponent.Layer layer || !Snapshot(layer).IdentityTransform ||
                layer.State.Name != skin.ReferenceState || layer.ActualState?.RsiDirections !=
                (skin.RotatingSingleFrame ? RsiDirectionType.Dir1 : RsiDirectionType.Dir4) ||
                !CMU3DSourceReference.Matches(layer.ActualRsi?.Path.ToString(), skin.ReferenceRsi))
                return false;
            var direction = (int) layer.EffectiveDirection(angle);
            if (skin.RotatingSingleFrame)
            {
                if (sprite.NoRotation || sprite.SnapCardinals)
                    return false;
                var local = Transform(uid).GridUid is {} grid ? angle - _transform.GetWorldRotation(grid) : angle;
                direction = local.GetCardinalDir() switch { Direction.East => 2, Direction.North => 1, Direction.West => 3, _ => 0 };
            }
            var axis = parts[0].Max.X - parts[0].Min.X < .5f ? "x" : "y";
            var key = $"{direction}{axis}";
            if (!skin.Strips.TryGetValue(key, out strips) || strips.Length != parts.Length)
                return false;
            skin.EmptyStrips.TryGetValue(key, out empty);
            tint = sprite.Color * layer.Color;
        }
        return strips != null;
    }

}
