using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Client.Utility;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TrySiliconPrint(CMU3DSceneCatalog catalog, EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key, out Vector2 offset, out float yaw, out float lift)
    {
        parts = [];
        key = string.Empty;
        offset = Vector2.Zero;
        yaw = lift = 0;
        if (!sprite.Visible || sprite.NoRotation || !sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 || sprite.Color != Color.White ||
            sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero)
            return false;
        SpriteComponent.Layer? print = null;
        foreach (var entry in sprite.AllLayers)
        {
            if (print != null || entry is not SpriteComponent.Layer layer || !layer.Visible ||
                layer.State.Name != "silicon" || layer.ActualState?.RsiDirections != RsiDirectionType.Dir1 ||
                layer.ActualState?.DelayCount != 2 || layer.Scale != Vector2.One || layer.Color != Color.White ||
                layer.Rotation != Angle.Zero || layer.Offset != Vector2.Zero || layer.Texture != null ||
                layer.Shader != null || layer.ShaderPrototype != null || layer.CopyToShaderParameters != null ||
                layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                !CMU3DSourceReference.Matches(Snapshot(layer).Rsi, model.ReferenceRsi))
                return false;
            print = layer;
        }
        if (print == null || Transform(uid) is not { GridUid: { } grid } xform || xform.ParentUid != grid)
            return false;

        var rotation = _transform.GetWorldRotation(grid);
        var local = xform.LocalPosition;
        var pivot = local + sprite.Offset;
        var wall = new Vector2(MathF.Floor(pivot.X) + .5f, MathF.Floor(pivot.Y) + .5f);
        float Depth(Vector2 center)
        {
            foreach (var peer in _ordered)
            {
                var distance = peer.Meta.EntityPrototype?.ID switch
                {
                    "CMWallSolarisReinforced" or "RMCWallStrataReinforced" => .478f,
                    "RMCWallHybrisaReinforced" => .58f,
                    _ => 0f,
                };
                if (distance == 0 || !peer.Sprite.Visible || TerminatingOrDeleted(peer.Uid))
                    continue;
                var backing = Transform(peer.Uid);
                if (backing.Anchored && backing.ParentUid == grid && backing.LocalPosition == center)
                    return distance;
            }
            return 0;
        }

        var depth = Depth(wall);
        if (depth == 0)
        {
            wall += Vector2.UnitY;
            depth = Depth(wall);
        }
        if (depth == 0 || Depth(wall - Vector2.UnitY) > 0)
            return false;
        lift = pivot.Y - wall.Y;
        if (lift < -.5f)
            lift += 1;
        yaw = (float) rotation.Theta;
        offset = rotation.RotateVec(new Vector2(sprite.Offset.X, wall.Y - local.Y - depth + .478f));

        var result = new List<CMU3DModelPart>(model.Parts);
        var frame = print.AnimationFrame;
        foreach (var suffix in new[] { "Left", "Right" })
        {
            if (catalog.SiliconSection(model.ID + suffix) is not { } section ||
                section.ReferenceRsi != model.ReferenceRsi || !section.SpriteStates.TryGetValue("silicon", out var pose) ||
                pose.Frames.Count != 2 || frame < 0 || frame >= pose.Frames.Count)
                return false;
            result.AddRange(pose.Frames[frame].Parts);
        }
        parts = result;
        key = $"silicon:{frame}";
        return true;
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? SiliconSection(string id) => _models.GetValueOrDefault(id);
}
