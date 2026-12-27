using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;
using Robust.Shared.Map.Components;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly Dictionary<EntityUid, Vector2?> _paperOffsets = [];
    private readonly HashSet<Entity<SpriteComponent>> _paperCandidates = [];

    private static bool WallCalendar(CMU3DModelPrototype model) =>
        model.ReferenceRsi == "_RMC14/Structures/Wallmounts/calendar.rsi" &&
        model.ID is "CMU3DMapRMCCalendarWeYa" or "CMU3DMapRMCCalendarSPP" or "CMU3DMapRMCCalendarUNMC";

    private static bool FlushStationSign(CMU3DModelPrototype model) =>
        model.WallPaper && (WallCalendar(model) ||
        model.ReferenceRsi == "Structures/Wallmounts/posters.rsi" &&
        model.ID.StartsWith("CMU3DMapStationPrint", StringComparison.Ordinal) ||
        model.ReferenceRsi == "Structures/Wallmounts/signs.rsi" &&
        model.ID.StartsWith("CMU3DMap", StringComparison.Ordinal) &&
        model.ID is not ("CMU3DMapSignDangerMed" or "CMU3DMapSignSecureSmallRed"));

    private bool TryFrameSignOffset(CMU3DSceneCatalog catalog,EntityUid uid, EntityUid gridUid, MapGridComponent grid, Vector2i tile,
        CMU3DModelPrototype sign, float yaw, out Vector2 offset)
    {
        offset = Vector2.Zero;
        var position = _transform.GetWorldPosition(uid);
        foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile))
        {
            if (!TryComp(other, out MetaDataComponent? meta) || meta.EntityPrototype is not { } prototype ||
                Array.IndexOf(sign.BackWallMountTargets, prototype.ID) < 0 ||
                catalog.Resolve(prototype.ID) is not { Exact: true } match ||
                !TryComp(other, out SpriteComponent? sprite) || !sprite.Visible || sprite.Rotation != Angle.Zero ||
                Vector2.DistanceSquared(position, _transform.GetWorldPosition(other)) > .0000000001f)
                continue;
            var support = match.Model;
            var supportYaw = CMU3DSceneLayout.RenderYaw(support, (float)_transform.GetWorldRotation(other).Theta,
                sprite.NoRotation, sprite.SnapCardinals);
            if (support.ConnectToNeighbours &&
                (!TryConnections(other, out var mask, out supportYaw) || (mask & 3) != 0))
                continue;
            if (MathF.Abs(MathF.IEEERemainder(supportYaw - yaw, MathF.Tau)) > .00001f)
                continue;
            // Station signs on straight fences and slatted timber bear on the
            // foremost solid behind their cut plate at this installation height.
            var distance = float.NegativeInfinity;
            foreach (var backing in support.Parts)
            {
                if (backing.Shape != CMU3DPartShape.Box)
                    continue;
                backing.Bounds(out var low, out var high);
                foreach (var plate in sign.Parts)
                {
                    if (plate.Surface != null)
                        continue;
                    plate.Bounds(out var a, out var b);
                    if (MathF.Min(b.X, high.X) - MathF.Max(a.X, low.X) > .00001f &&
                        MathF.Min(b.Z, high.Z) - MathF.Max(a.Z, low.Z) > .00001f)
                        distance = MathF.Max(distance, b.Y - low.Y);
                }
            }
            if (!float.IsFinite(distance))
                continue;
            offset = distance * new Vector2(MathF.Sin(yaw), -MathF.Cos(yaw));
            return true;
        }
        return false;
    }

    // The offset selects an adjacent wall. Preserve the position along the
    // wall and the lift above the standard hanging height.
    private bool TryAdjacentPaper(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out Vector2 shift, out float yaw, out float lift)
    {
        shift = Vector2.Zero;
        yaw = lift = 0;
        if (!model.WallPaper || model.ReferenceRsi != "_RMC14/Structures/Wallmounts/posters.rsi" ||
            !TryComp(uid, out TransformComponent? xform) || !xform.Anchored ||
            xform.LocalRotation != Angle.Zero || xform.GridUid is not { } gridUid ||
            xform.ParentUid != gridUid || !TryComp(gridUid, out MapGridComponent? grid))
            return false;

        var pixels = 32 * sprite.Offset;
        var wall = (model.ReferencePrototype, pixels.X, pixels.Y) switch
        {
            ("CMPosterSafetyGuidance", 6, 36) => "CMWallSolaris",
            ("CMPosterSafetyGuidance", 0, 38) or ("CMPosterSafetyGuidance", 13, 33) or
            ("CMPosterSafetyGuidance", -11, 36) or ("CMPosterSafetyGuidance", -5, 42) or
            ("CMPosterRememberIo", 14, 32) or ("CMPosterPresident", 10, 30) or
            ("CMPosterMissJanuary", -8, 34) or ("CMPosterMissJanuary", -30, 0) or
            ("CMPostEat", 30, 0) or ("CMPosterSuspicious", -4, 32) => "CMWallSolarisReinforced",
            ("CMPosterMrUniverse1", -10, 34) or ("CMPosterMissJanuary", 5, 42) or
            ("CMPosterRocker1", -22, 5) or ("CMPosterSuspicious", -25, 12) => "WallWood",
            _ => null,
        };
        if (wall == null)
            return false;
        var dx = (int) MathF.Round(sprite.Offset.X);
        var dy = (int) MathF.Round(sprite.Offset.Y);
        var tile = _map.TileIndicesFor(gridUid, grid, xform.Coordinates) + new Vector2i(dx, dy);
        var count = 0;
        foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile))
        {
            if (MetaData(other).EntityPrototype?.ID == wall &&
                Transform(other).LocalPosition == xform.LocalPosition + new Vector2(dx, dy))
                count++;
        }
        if (count != 1)
            return false;

        var lateral = dy != 0 ? sprite.Offset.X : sprite.Offset.Y;
        lift = dy != 0 ? sprite.Offset.Y - dy : 0;
        if (wall == "WallWood")
        {
            lateral = Math.Clamp(lateral, -.25f, .25f);
            lift = MathF.Min(lift, 3 / 32f);
        }

        // The upper trim projects 0.022 tiles beyond the central panel.
        var recess = 2.11875f + lift <= 2.3f ? .022f : 0;
        var local = dy != 0 ? new Vector2(lateral, dy + recess) : new Vector2(dx * (1 + recess), lateral);
        var gridYaw = (float) _transform.GetWorldRotation(gridUid).Theta;
        shift = CMU3DSpriteAppearance.RotateOffset(local, gridYaw);
        yaw = gridYaw - dx * MathF.PI / 2;
        return true;
    }

    internal bool TryBillboardBeam(EntityUid uid, string? owner, float yaw, out Vector2 offset, out float lift)
    {
        offset = Vector2.Zero;
        lift = 0;
        var xform = Transform(uid);
        if (!xform.Anchored || xform.GridUid is not { } gridUid || xform.ParentUid != gridUid ||
            !TryComp(gridUid, out MapGridComponent? grid))
            return false;

        var angle = (float) xform.LocalRotation.Theta;
        var dx = 0;
        var shift = 0f;
        string beam;
        if (owner is ("RMCOverheadBillboardBigger4" or "RMCOverheadBillboard4E") &&
            MathF.Abs(angle - MathF.PI / 2) < .00001f)
        {
            dx = -1;
            shift = 1;
            beam = "RMCOverheadLatticeVertical3";
        }
        else if (owner == "RMCOverheadBillboardWallmount20" && MathF.Abs(angle + MathF.PI / 2) < .00001f)
        {
            beam = "RMCOverheadLatticeVertical3A";
            shift = .27f;
            lift = .12f;
        }
        else if (owner is ("RMCOverheadBillboardBigger4" or "RMCOverheadBillboard3C") &&
                 MathF.Abs(angle) < .00001f)
        {
            beam = "RMCOverheadLatticeHorizontal6C";
            lift = .02f;
        }
        else
            return false;

        var tile = _map.TileIndicesFor(gridUid, grid, xform.Coordinates) + new Vector2i(dx, 0);
        foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile))
        {
            if (MetaData(other).EntityPrototype?.ID != beam ||
                Transform(other).LocalPosition != xform.LocalPosition + new Vector2(dx, 0))
                continue;
            offset = CMU3DSpriteAppearance.RotateOffset(new Vector2(0, shift), yaw);
            return true;
        }
        return false;
    }

    internal bool TryPaperPose(CMU3DSceneCatalog catalog,EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out CMU3DWallPaperPose pose)
    {
        pose = default;
        var calendar = WallCalendar(model);
        if (!CMU3DWallPaper.ValidModel(model) || !sprite.Visible || sprite.Color.A <= 0 || sprite.ContainerOccluded ||
            !sprite.AddToTree || sprite.NoRotation || !sprite.SnapCardinals && !calendar || sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count > 0 ||
            !TryComp(uid, out TransformComponent? xform) || !xform.Anchored && !calendar ||
            !TryComp(xform.GridUid, out MapGridComponent? grid))
            return false;
        SpriteComponent.Layer? basis = null;
        foreach (var layer in sprite.AllLayers)
        {
            if (!layer.Visible || layer.Color.A <= 0 || !layer.RsiState.IsValid && layer.Texture == null)
                continue;
            if (basis != null || layer is not SpriteComponent.Layer actual)
                return false;
            basis = actual;
        }
        if (basis?.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
            ((ISpriteLayer) basis).ActualRsi?.Size != new Vector2i(32, 32) || basis.CopyToShaderParameters != null ||
            basis.DirOffset != SpriteComponent.DirectionOffset.None)
            return false;
        var source = Snapshot(basis);
        if (!source.IdentityTransform || source.Color != Color.White || source.Frame != 0 ||
            !CMU3DSourceReference.Matches(source.Rsi, model.ReferenceRsi) || source.State != model.ReferenceState)
            return false;
        var position = _transform.GetWorldPosition(xform);
        if (sprite.Offset != Vector2.Zero)
        {
            if (!TryAdjacentPaper(uid, sprite, model, out var shift, out var facing, out var lift) ||
                !CMU3DWallPaper.TryPose(model, uid, position, sprite.DrawDepth, sprite.RenderOrder,
                    position + shift, facing, false, out pose))
                return false;
            var face = pose.Face;
            pose = pose with { Face = new Box2(face.Left, face.Bottom + lift, face.Right, face.Top + lift) };
            return true;
        }
        var yaw = CMU3DSceneLayout.RenderYaw(model, (float) _transform.GetWorldRotation(xform).Theta,
            sprite.NoRotation, sprite.SnapCardinals);
        var gridYaw = (float) _transform.GetWorldRotation(xform.GridUid!.Value).Theta;
        if (MathF.Abs(MathF.Sin(2 * (yaw - gridYaw))) > .00001f ||
            !TryResolvedWallMount(catalog,uid, model, ref yaw, out var inside, out var offset))
            return false;
        return CMU3DWallPaper.TryPose(model, uid, position, sprite.DrawDepth, sprite.RenderOrder,
            position + offset, yaw, inside, out pose);
    }

    private bool TryPaperOffset(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model, out Vector2 offset)
    {
        offset = Vector2.Zero;
        if (_paperOffsets.TryGetValue(uid, out var cached))
        {
            offset = cached ?? Vector2.Zero;
            return cached.HasValue;
        }
        if (!TryPaperPose(_catalog!,uid, sprite, model, out var first) || !TryComp(uid, out TransformComponent? xform))
        {
            _paperOffsets[uid] = null;
            return false;
        }
        var papers = new List<CMU3DWallPaperPose> { first };
        var seen = new HashSet<EntityUid> { uid };
        var valid = true;
        for (var index = 0; index < papers.Count && valid; index++)
        {
            var paper = papers[index];
            _paperCandidates.Clear();
            // Each paper is at most one tile wide. Discover the entire overlap chain,
            // including off-camera sources, instead of ranking only captured entities.
            _lookup.GetEntitiesIntersecting(xform.MapID,
                new Box2(paper.SourcePosition - new Vector2(2), paper.SourcePosition + new Vector2(2)),
                _paperCandidates, LookupFlags.Uncontained);
            foreach (var (other, otherSprite) in _paperCandidates)
            {
                if (seen.Contains(other) || TerminatingOrDeleted(other) || !otherSprite.Visible || otherSprite.Color.A <= 0 ||
                    !TryComp(other, out MetaDataComponent? meta) || meta.EntityPrototype is not { } prototype ||
                    _catalog?.Resolve(prototype.ID) is not { Exact: true } match || !match.Model.WallPaper ||
                    !TryComp(other, out TransformComponent? otherXform) || otherXform.GridUid != xform.GridUid ||
                    (meta.Flags & (MetaDataFlags.Detached | MetaDataFlags.InContainer)) != 0 ||
                    _containers.IsEntityOrParentInContainer(other, meta, otherXform))
                    continue;
                if (!TryPaperPose(_catalog!,other, otherSprite, match.Model, out var neighbor))
                {
                    // Unknown adjacent paper cannot safely participate in an inferred stack.
                    valid = false;
                    break;
                }
                if (!CMU3DWallPaper.Overlaps(paper, neighbor))
                    continue;
                seen.Add(other);
                papers.Add(neighbor);
                if (papers.Count > CMU3DWallPaper.Limit)
                {
                    valid = false;
                    break;
                }
            }
        }
        if (!valid || !CMU3DWallPaper.TryOffsets(papers, out var offsets))
        {
            foreach (var paper in papers)
                _paperOffsets[paper.Uid] = null;
            return false;
        }
        foreach (var (source, value) in offsets)
            _paperOffsets[source] = value;
        offset = offsets[uid];
        return true;
    }
}
