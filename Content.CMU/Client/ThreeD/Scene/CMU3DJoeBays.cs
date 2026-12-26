using System.Linq;
using System.Numerics;

namespace Content.Client.CMU14.ThreeD.Scene;

// The occupied and empty prints have the same rear panel. Draw that shell once.
// Consider only exact, visible models that have already been admitted to this view.
internal sealed class CMU3DJoeBays
{
    private readonly List<(EntityUid Id, EntityUid Parent, Vector2 Position, float Yaw, bool Empty)> _bays = [];

    public static bool IsFixed(string? owner, string model) => (owner, model) is
        ("CMUCharonsCruciblePropInvulnWorkingJoeLargeStorage", "CMU3DJoeStorageBluebag1") or
        ("CMUCharonsCruciblePropInvulnWorkingJoeLargeStorageWorkingJoeStorageBluebag2Alt", "CMU3DJoeStorageBluebag2") or
        ("CMUCharonsCruciblePropInvulnWorkingJoeLargeStorageWorkingJoeStorageEmptyAlt", "CMU3DJoeStorageEmpty");

    public void Add(EntityUid id, EntityUid parent, Vector2 position, float yaw, string model)
    {
        _bays.Add((id, parent, position, yaw, model == "CMU3DJoeStorageEmpty"));
    }

    internal HashSet<EntityUid> Backings()
    {
        HashSet<EntityUid> hidden = [];
        foreach (var group in _bays.GroupBy(bay => (bay.Parent, bay.Position, bay.Yaw)))
        {
            if (group.Count() == 2 && group.Count(bay => bay.Empty) == 1)
                hidden.Add(group.Single(bay => bay.Empty).Id);
        }

        return hidden;
    }

    public void Fit(List<CMU3DSceneBox> boxes)
    {
        var hidden = Backings();
        if (hidden.Count > 0)
            boxes.RemoveAll(box => box.Source is { } id && hidden.Contains(id));
    }
}
