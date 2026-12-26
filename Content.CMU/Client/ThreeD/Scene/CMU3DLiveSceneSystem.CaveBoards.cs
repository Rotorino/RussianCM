using System.Numerics;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly Dictionary<Vector2, ((int, uint, float, EntityUid) Order, EntityUid Uid)> _boardsAt = [];
    private readonly HashSet<EntityUid> _boardCovers = [];
    private readonly HashSet<EntityUid> _coveredBoards = [];

    private void FindCaveBoardContacts()
    {
        _boardsAt.Clear();
        (int, uint, float, EntityUid) Order(EntityUid uid, SpriteComponent sprite, float y) =>
            CMU3DOutdoorAppearance.StainDrawOrder(sprite.DrawDepth, sprite.RenderOrder, y,
                sprite.Offset.Y + _sprites.GetLocalBounds((uid, sprite)).Bottom, uid);

        foreach (var candidate in _ordered)
        {
            if (candidate.Meta.EntityPrototype?.ID is not ("DecorFloorBoard12" or "DecorFloorBoard7"))
                continue;
            _boardsAt[candidate.Position] = (Order(candidate.Uid, candidate.Sprite, candidate.Position.Y), candidate.Uid);
        }
        if (_boardsAt.Count == 0)
            return;
        foreach (var candidate in _ordered)
        {
            if (candidate.Meta.EntityPrototype?.ID is not ("DecorFloorPaper2" or "DecorFloorFood2") ||
                !_boardsAt.TryGetValue(candidate.Position, out var board) ||
                Order(candidate.Uid, candidate.Sprite, candidate.Position.Y).CompareTo(board.Order) <= 0)
                continue;
            _coveredBoards.Add(board.Uid);
            _boardCovers.Add(candidate.Uid);
        }
    }
}
