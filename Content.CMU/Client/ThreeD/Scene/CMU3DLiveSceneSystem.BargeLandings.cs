using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly Dictionary<EntityUid, string> _bargeLandings = [];

    internal void FindBargeLandings(CMU3DSceneCatalog catalog, IEnumerable<EntityUid> candidates)
    {
        _bargeLandings.Clear();
        var sites = candidates.Where(uid => MetaData(uid).EntityPrototype?.ID is "CMPlatform" or "RMCBargeFloat" or "RMCPlatformCornerSmall" or "RMCOrbitalCannonCable")
            .Where(uid => Transform(uid).GridUid is { } grid && Transform(uid).ParentUid == grid)
            .GroupBy(uid => (Transform(uid).ParentUid, Transform(uid).LocalPosition,
                Corner: MetaData(uid).EntityPrototype?.ID is "RMCPlatformCornerSmall" or "RMCOrbitalCannonCable"));
        foreach (var site in sites)
        {
            var peers = site.ToArray();
            if (peers.Length != 2 || MetaData(peers[0]).EntityPrototype?.ID == MetaData(peers[1]).EntityPrototype?.ID)
                continue;
            if (site.Key.Corner)
            {
                var cap = MetaData(peers[0]).EntityPrototype?.ID == "RMCPlatformCornerSmall" ? peers[0] : peers[1];
                var wire = cap == peers[0] ? peers[1] : peers[0];
                if (Math.Abs(Math.Sin(_transform.GetWorldRotation(cap).Theta/2)) < 1e-5 &&
                    Math.Abs(Math.Sin(_transform.GetWorldRotation(wire).Theta/2)) < 1e-5 &&
                    TryComp<SpriteComponent>(wire, out var bundle) && TryComp<SpriteComponent>(cap, out var corner) &&
                    catalog.Resolve("RMCOrbitalCannonCable") is { Exact:true } cableMatch &&
                    TrySpriteParts(bundle, cableMatch.Model, out _, out _) &&
                    corner.Visible && !corner.NoRotation && !corner.GranularLayersRendering && !corner.EnableDirectionOverride &&
                    corner.Offset == Vector2.Zero && corner.Scale == Vector2.One && corner.Rotation == Angle.Zero &&
                    _sprites.GetPostShaders(corner).Count == 0 && corner.AllLayers.Count(l => l.Visible) == 1 &&
                    _sprites.TryGetLayer((cap,corner), 0, out var ink, false) && ink.Visible && ink.State.Name == "platform_deco" &&
                    ink.Color == Color.White && Snapshot(ink).IdentityTransform && ink.CopyToShaderParameters == null &&
                    ink.DirOffset == SpriteComponent.DirectionOffset.None && ink.ActualState?.RsiDirections == RsiDirectionType.Dir4 &&
                    CMU3DSourceReference.Matches(Snapshot(ink).Rsi, "_RMC14/Structures/platforms.rsi") &&
                    (corner.DrawDepth,corner.RenderOrder,cap).CompareTo((bundle.DrawDepth,bundle.RenderOrder,wire)) > 0)
                    _bargeLandings[cap] = "CMU3DMapDeckCableCorner";
                continue;
            }
            var platform = MetaData(peers[0]).EntityPrototype?.ID == "CMPlatform" ? peers[0] : peers[1];
            var floating = platform == peers[0] ? peers[1] : peers[0];
            var yaw = (float)_transform.GetWorldRotation(platform).Theta;
            if (MathF.Abs(MathF.Cos(yaw)) > 1e-5f ||
                MathF.Abs(MathF.Sin((float)_transform.GetWorldRotation(floating).Theta / 2)) > 1e-5f ||
                !TryComp<SpriteComponent>(platform, out var edge) || !TryComp<SpriteComponent>(floating, out var raft) ||
                catalog.Resolve("RMCBargeFloat") is not { Exact:true } match ||
                !TrySpriteParts(raft, match.Model, out _, out _) || !edge.Visible || edge.NoRotation ||
                edge.GranularLayersRendering || edge.EnableDirectionOverride || edge.Offset != Vector2.Zero ||
                edge.Scale != Vector2.One || edge.Rotation != Angle.Zero || _sprites.GetPostShaders(edge).Count != 0 ||
                edge.AllLayers.Count(l => l.Visible) != 1 ||
                !_sprites.TryGetLayer((platform, edge), 0, out var basis, false) || !basis.Visible ||
                basis.State.Name != "platform" || basis.Color != Color.White || !Snapshot(basis).IdentityTransform ||
                basis.ActualState?.RsiDirections != RsiDirectionType.Dir4 || basis.CopyToShaderParameters != null ||
                basis.DirOffset != SpriteComponent.DirectionOffset.None ||
                !CMU3DSourceReference.Matches(Snapshot(basis).Rsi, "_RMC14/Structures/platforms.rsi"))
                continue;
            // Same grid pivot and centered, square bounds at cardinal angles.
            // Clyde breaks ties in draw depth and render order using the client UID.
            var above = (raft.DrawDepth, raft.RenderOrder, floating).CompareTo((edge.DrawDepth, edge.RenderOrder, platform)) > 0;
            var side = MathF.Sin(yaw)>0 ? "East" : "West";
            _bargeLandings[platform] = "CMU3DMapBargeLanding"+side+(above ? "" : "Upper");
            if (above)
                _bargeLandings[floating] = "CMU3DMapBargeFloat"+side;
        }
    }

    internal CMU3DSceneMatch? BargeLanding(CMU3DSceneCatalog catalog, EntityUid uid, CMU3DSceneMatch? source) =>
        source is { Exact:true } exact && _bargeLandings.TryGetValue(uid, out var id)
            ? catalog.BargeLanding(exact, id) : source;
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DSceneMatch BargeLanding(CMU3DSceneMatch source, string id) =>
        _models.TryGetValue(id, out var model) ? source with { Model=model } : source;
}
