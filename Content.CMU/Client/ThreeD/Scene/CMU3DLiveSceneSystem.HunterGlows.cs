using Robust.Client.GameObjects;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly Dictionary<EntityUid, byte> _glowRanks = [];
    private readonly Dictionary<EntityUid, byte> _deckGlowThresholds = [];
    private readonly List<((int, uint, float, EntityUid) Order, EntityUid Uid, bool Glow)> _deckSprites = [];

    private void RankHunterGlows()
    {
        _deckSprites.Clear();
        var glowCount = 0;
        var hasPelt = false;
        foreach (var candidate in _ordered)
        {
            var prototype = candidate.Meta.EntityPrototype?.ID;
            if (prototype == null || !prototype.StartsWith("CMUHunterShip", StringComparison.Ordinal))
                continue;
            if (prototype.StartsWith("CMUHunterShipPlacedObjStructurePropIceColonyTigerRug", StringComparison.Ordinal))
            {
                hasPelt = true;
                continue;
            }
            var glow = prototype.StartsWith("CMUHunterShipPlacedObjEffectHunterGlowingShape", StringComparison.Ordinal);
            if (!glow && !prototype.Contains("Platform", StringComparison.Ordinal))
                continue;
            var sprite = candidate.Sprite;
            // These fixed-direction deck sprites use Clyde's unrotated bounds.
            if (!sprite.NoRotation || sprite.Rotation != Angle.Zero)
                continue;
            if (glow && CMU3DOutdoorAppearance.Resolve(prototype, sprite) != CMU3DOutdoorSprite.HunterGlow)
                continue;
            var bottom = sprite.Offset.Y + _sprites.GetLocalBounds((candidate.Uid, sprite)).Bottom;
            var key = CMU3DOutdoorAppearance.StainDrawOrder(sprite.DrawDepth, sprite.RenderOrder,
                candidate.Position.Y, bottom, candidate.Uid);
            _deckSprites.Add((key, candidate.Uid, glow));
            if (glow)
                glowCount++;
        }
        if (glowCount > byte.MaxValue || glowCount == 0 && !hasPelt)
            return;

        _deckSprites.Sort((a, b) => a.Order.CompareTo(b.Order));
        byte earlier = 0;
        foreach (var entry in _deckSprites)
        {
            if (entry.Glow)
                _glowRanks[entry.Uid] = earlier++;
            else
                _deckGlowThresholds[entry.Uid] = earlier;
        }
    }
}
