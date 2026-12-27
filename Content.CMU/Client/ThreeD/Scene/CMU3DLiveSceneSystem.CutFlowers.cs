using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Maths;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private void PlaceCutFlowers()
    {
        foreach (var flower in _surfaceProps)
        {
            if (!flower.Exact || flower.Model.ID is not ("CMU3DPlanetFoodPoppy" or "CMU3DPlanetFoodSunflower") ||
                !_surfaceOffsets.TryGetValue(flower.Uid, out var offset) ||
                !TryComp(flower.Uid, out SpriteComponent? flowerSprite))
                continue;
            foreach (var sheet in _surfaceProps)
            {
                if (!sheet.Exact || sheet.Position != flower.Position ||
                    !sheet.Model.ID.StartsWith("CMU3DBedsheet", StringComparison.Ordinal) ||
                    !_surfaceOffsets.TryGetValue(sheet.Uid, out var sheetOffset) ||
                    !TryComp(sheet.Uid, out SpriteComponent? sheetSprite))
                    continue;
                var flowerOrder = FlowerSortOrder(flower.Uid, flowerSprite);
                if (flowerOrder.CompareTo(FlowerSortOrder(sheet.Uid, sheetSprite)) <= 0)
                    continue;
                offset.Z = FoldedLinenHeight(sheet.Model, sheetOffset.Z, offset.Z);
            }
            _surfaceOffsets[flower.Uid] = offset;
        }
    }

    private static float FoldedLinenHeight(CMU3DModelPrototype sheet, float sheetHeight, float flowerHeight)
    {
        foreach (var part in sheet.Parts)
        {
            if (part.Label == "original upper cloth weave and stripes" && part.Valid &&
                part.Min.X <= 0 && part.Max.X >= 0 && part.Min.Y <= 0 && part.Max.Y >= 0)
                return Math.Max(flowerHeight, sheetHeight + part.Max.Z + .002f);
        }
        return flowerHeight;
    }

    private (int, uint, float, EntityUid) FlowerSortOrder(EntityUid uid, SpriteComponent sprite)
    {
        var bounds = _sprites.CalculateBounds((uid, sprite), Vector2.Zero, _transform.GetWorldRotation(uid), Angle.Zero)
            .CalcBoundingBox();
        return CMU3DOutdoorAppearance.StainDrawOrder(sprite.DrawDepth, sprite.RenderOrder,
            _transform.GetWorldPosition(uid).Y, bounds.Bottom, uid);
    }
}
